"""Wrapped CT multi-target kangaroo for C-Theory phase 3."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .ctheory import base_wrap, phase3_q_from_r1, reconstruct_k
from .fast_ec import decompress_pubkey, point_add, scalar_mul, verify_private_key
from .reduction import dp_storage_key, optimal_dp_bits
from .secp256k1 import N, P


@dataclass
class WrappedHit:
    private_key: int
    r1: int
    c1: int
    ewrap: int
    wild_hops: int


def _jump_table(size: int = 32) -> list[int]:
    return [1 << (i % 20) for i in range(size)]


def _precompute_jumps(size: int = 32) -> tuple[list[int], list[tuple[int, int] | None]]:
    jumps = _jump_table(size)
    return jumps, [scalar_mul(j) for j in jumps]


def _step(
    pos: tuple[int, int],
    dist: int,
    jumps: list[int],
    jump_pts: list[tuple[int, int] | None],
) -> tuple[tuple[int, int] | None, int]:
    j = jumps[pos[0] % len(jumps)]
    jp = jump_pts[pos[0] % len(jump_pts)]
    if jp is None:
        return None, dist
    return point_add(pos, jp), (dist + j) % N


def _q_from_base(pubkey_hex: str, base: int) -> tuple[int, int]:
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
    max_wild_steps: int = 5_000_000,
    tame_kangaroos: int = 8,
    seed: int = 0,
    range_min: int | None = None,
    range_max: int | None = None,
) -> WrappedHit | None:
    """
    Multi-target wrapped kangaroo (C-Theory v8.1 simplified).

    Wild walks [0, span). Tame herds start from Q_wrap(r)=P−base_wrap(r)·G for r in window.
    On collision: k = base_wrap(r) + (tame_dist − wild_dist) + m·L, m ∈ {−1,0,1}.
    """
    if window < 1 or r1_mid < 1:
        return None

    span = span if span is not None else max(1, min(3 * r1_mid * window, 1 << 28))
    L = r1_mid * r1_mid
    dp_bits = optimal_dp_bits(span)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    r_lo = max(1, r1_mid - window)
    r_hi = r1_mid + window
    r_count = r_hi - r_lo + 1

    tame: dict[int, tuple[int, int, int]] = {}
    sqrt_span = max(1000, int(span**0.5))
    tame_steps = min(max_wild_steps // 4, max(50_000, sqrt_span * 8))
    herds_per_r = max(1, tame_kangaroos // min(r_count, 16))

    for r in range(r_lo, r_hi + 1):
        base = base_wrap(r, c1, r1_mid)
        try:
            q = _q_from_base(pubkey_hex, base)
        except ValueError:
            continue
        for _ in range(herds_per_r):
            offset = rng.randrange(0, span)
            dist = offset
            pos = point_add(q, scalar_mul(offset))
            if pos is None:
                continue
            for _ in range(tame_steps):
                if (pos[0] >> (256 - dp_bits)) == 0:
                    tame.setdefault(dp_storage_key(pos[0]), (dist, r, base))
                pos, dist = _step(pos, dist, jumps, jump_pts)
                if pos is None:
                    break

    if not tame:
        return None

    wild_steps = min(max_wild_steps, max(100_000, sqrt_span * 12))
    for _ in range(tame_kangaroos):
        dist_w = rng.randrange(0, span)
        pos_w = scalar_mul(dist_w)
        if pos_w is None:
            continue
        for hop in range(1, wild_steps + 1):
            if (pos_w[0] >> (256 - dp_bits)) == 0:
                hit = tame.get(dp_storage_key(pos_w[0]))
                if hit is not None:
                    tame_dist, r_hit, base_hit = hit
                    ewrap = (tame_dist - dist_w) % N
                    for m in (-1, 0, 1):
                        k = base_hit + ewrap + m * L
                        if range_min is not None and k < range_min:
                            continue
                        if range_max is not None and k > range_max:
                            continue
                        if verify_private_key(k, pubkey_hex):
                            return WrappedHit(
                                private_key=k,
                                r1=r_hit,
                                c1=c1,
                                ewrap=ewrap + m * L,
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
    max_wild_steps: int = 5_000_000,
    seed: int = 0,
) -> int | None:
    """Direct D1 kangaroo: k = R1³ + C1·R1² + D1."""
    from .kangaroo import pollard_kangaroo

    if d1_lo > d1_hi:
        return None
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
    max_wild_steps: int = 5_000_000,
    seed: int = 0,
    use_wrapped: bool = True,
    window: int = 7,
) -> tuple[int, int, int] | None:
    """
    Phase 3: try C1=0 first (most common), then 1, 2.
    Returns (k, c1, delta2_unused) on hit.
    """
    c1_order = (0, 1, 2)
    for c1 in c1_order:
        base = r1**3 + c1 * r1 * r1
        d1_lo = max(0, k_lo - base)
        d1_hi = min(r1 * r1 - 1, k_hi - base)
        if d1_lo > d1_hi:
            continue

        width = d1_hi - d1_lo + 1
        if width <= (1 << 34):
            k = d1_kangaroo(
                pubkey_hex,
                r1,
                c1,
                d1_lo,
                d1_hi,
                max_wild_steps=max_wild_steps,
                seed=seed ^ (c1 << 4),
            )
            if k is not None:
                return k, c1, 0

        if use_wrapped:
            hit = wrapped_ct_kangaroo(
                pubkey_hex,
                r1,
                c1,
                window=window,
                max_wild_steps=max_wild_steps,
                seed=seed ^ (c1 << 6),
                range_min=k_lo,
                range_max=k_hi,
            )
            if hit:
                return hit.private_key, hit.c1, hit.ewrap

    return None
