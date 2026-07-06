"""Wrapped CT multi-target kangaroo for C-Theory phase 3."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import lru_cache

from .ctheory import (
    d1_kangaroo_budget,
    phase3_cpu_budget,
    phase3_mode,
    phase3_q_from_r1,
    puzzle_bounded_d1,
    reconstruct_k,
    wrapped_ct_window,
)
from .ctheory import base_wrap
from .fast_ec import cached_pubkey_point, decompress_pubkey, point_add, scalar_mul, verify_private_key
from .kangaroo import _is_dp, _kangaroo_count, _precompute_jumps, _step, _x_key, pollard_kangaroo, recommended_steps
from .reduction import optimal_dp_bits
from .research import c1_search_order
from .secp256k1 import N, P


@dataclass
class WrappedHit:
    private_key: int
    r1: int
    c1: int
    ewrap: int
    wild_hops: int


@lru_cache(maxsize=256)
def _q_from_base_cached(pubkey_hex: str, base: int) -> tuple[int, int]:
    pt = decompress_pubkey(pubkey_hex)
    off = scalar_mul(base)
    if off is None:
        raise ValueError("bad base scalar")
    q = point_add(pt, (off[0], (-off[1]) % P))
    if q is None:
        raise ValueError("degenerate Q")
    return q


def wrapped_ct_kangaroo(
    pubkey_hex: str,
    r1_mid: int,
    c1: int,
    *,
    window: int,
    span: int | None = None,
    max_wild_steps: int | None = None,
    tame_kangaroos: int = 8,
    seed: int = 0,
    range_min: int | None = None,
    range_max: int | None = None,
) -> WrappedHit | None:
    if window < 1 or r1_mid < 1:
        return None

    if span is None or max_wild_steps is None:
        auto_span, auto_steps = phase3_cpu_budget(r1_mid, window)
        span = span if span is not None else auto_span
        max_wild_steps = max_wild_steps if max_wild_steps is not None else auto_steps

    span = max(1, span)
    L = r1_mid * r1_mid
    dp_bits = optimal_dp_bits(span)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    r_lo = max(1, r1_mid - window)
    r_hi = r1_mid + window
    sqrt_span = max(1000, math.isqrt(span))
    if tame_kangaroos <= 8:
        tame_kangaroos = _kangaroo_count(span)
    tame_steps = min(max_wild_steps // 3, max(80_000, sqrt_span * 8))
    herds_per_r = max(1, tame_kangaroos // min(r_hi - r_lo + 1, 8))

    tame: dict[int, tuple[int, int, int]] = {}
    for r in range(r_lo, r_hi + 1):
        base = base_wrap(r, c1, r1_mid)
        try:
            q = _q_from_base_cached(pubkey_hex, base)
        except ValueError:
            continue
        for _ in range(herds_per_r):
            offset = rng.randrange(0, span)
            dist = offset
            pos = point_add(q, scalar_mul(offset))
            if pos is None:
                continue
            for _ in range(tame_steps):
                x = pos[0]
                if _is_dp(x, dp_bits):
                    tame.setdefault(_x_key(x, True), (dist, r, base))
                pos, dist = _step(pos, dist, jumps, jump_pts)
                if pos is None:
                    break

    if not tame:
        return None

    wild_steps = min(max_wild_steps, max(150_000, sqrt_span * 12))
    target_pt = cached_pubkey_point(pubkey_hex)
    for _ in range(tame_kangaroos):
        dist_w = rng.randrange(0, span)
        pos_w = scalar_mul(dist_w)
        if pos_w is None:
            continue
        for hop in range(1, wild_steps + 1):
            x = pos_w[0]
            if _is_dp(x, dp_bits):
                hit = tame.get(_x_key(x, True))
                if hit is not None:
                    tame_dist, r_hit, base_hit = hit
                    delta = tame_dist - dist_w
                    m_range = max(1, window)
                    for m in range(-m_range, m_range + 1):
                        k = base_hit + delta + m * L
                        if range_min is not None and k < range_min:
                            continue
                        if range_max is not None and k > range_max:
                            continue
                        if scalar_mul(k) == target_pt:
                            return WrappedHit(
                                private_key=k,
                                r1=r_hit,
                                c1=c1,
                                ewrap=delta + m * L,
                                wild_hops=hop,
                            )
            pos_w, dist_w = _step(pos_w, dist_w, jumps, jump_pts)
            if pos_w is None:
                break

    return None


def d1_kangaroo(
    pubkey_hex: str,
    r1: int,
    c1: int,
    d1_lo: int,
    d1_hi: int,
    *,
    max_wild_steps: int | None = None,
    seed: int = 0,
) -> int | None:
    if d1_lo > d1_hi:
        return None
    if max_wild_steps is None:
        max_wild_steps = recommended_steps(d1_lo, d1_hi)
    q = phase3_q_from_r1(pubkey_hex, r1, c1)
    res = pollard_kangaroo(q, d1_lo, d1_hi, max_wild_steps=max_wild_steps, seed=seed)
    if res is None:
        return None
    k = reconstruct_k(r1, c1, res.private_key)
    if verify_private_key(k, pubkey_hex):
        return k
    return None


def phase3_search(
    pubkey_hex: str,
    r1: int,
    k_lo: int,
    k_hi: int,
    *,
    max_wild_steps: int | None = None,
    seed: int = 0,
    use_wrapped: bool = True,
    window: int = 7,
    n: int = 135,
) -> tuple[int, int, int] | None:
    """Phase 3: wrapped CT (low-N) or direct D1 kangaroo (N≥130)."""
    mode = phase3_mode(r1, n, window)
    _, auto_steps = phase3_cpu_budget(r1, window)
    budget = max_wild_steps if max_wild_steps is not None else auto_steps

    for c1 in c1_search_order(n):
        d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
        if d1_lo > d1_hi:
            continue

        width = d1_hi - d1_lo + 1
        steps = min(budget, recommended_steps(d1_lo, d1_hi))

        if width.bit_length() <= 36:
            k = d1_kangaroo(
                pubkey_hex, r1, c1, d1_lo, d1_hi,
                max_wild_steps=steps, seed=seed ^ (c1 << 4),
            )
            if k is not None:
                return k, c1, 0

        if mode == "d1" or not use_wrapped:
            full_lo, full_hi, full_steps = d1_kangaroo_budget(r1)
            k = d1_kangaroo(
                pubkey_hex, r1, c1, full_lo, full_hi,
                max_wild_steps=min(budget, full_steps),
                seed=seed ^ (c1 << 4),
            )
            if k is not None:
                return k, c1, 0
            continue

        if use_wrapped:
            span, wsteps = phase3_cpu_budget(r1, window)
            hit = wrapped_ct_kangaroo(
                pubkey_hex, r1, c1,
                window=window, span=span,
                max_wild_steps=min(budget, wsteps),
                seed=seed ^ (c1 << 6),
                range_min=k_lo, range_max=k_hi,
            )
            if hit:
                return hit.private_key, hit.c1, hit.ewrap

    return None
