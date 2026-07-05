"""CPU Pollard kangaroo for bounded ECDLP on secp256k1."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import lru_cache

from .fast_ec import decompress_pubkey, point_add, scalar_mul, verify_private_key
from .reduction import dp_storage_key, optimal_dp_bits
from .secp256k1 import N, P


@dataclass
class KangarooResult:
    private_key: int
    range_min: int
    range_max: int
    tame_hits: int
    wild_hops: int
    dp_bits: int


_JUMP_SIZE = 32
_JUMP_MASK = _JUMP_SIZE - 1


@lru_cache(maxsize=64)
def _precompute_jumps(size: int = _JUMP_SIZE) -> tuple[tuple[int, ...], tuple[tuple[int, int] | None, ...]]:
    # Distinct power-of-two jumps for good mixing on secp256k1.
    jumps = tuple(1 << i for i in range(size))
    points = tuple(scalar_mul(j) for j in jumps)
    return jumps, points


def warmup_kangaroo() -> None:
    """Precompute jump table (call in worker processes)."""
    _precompute_jumps()


@lru_cache(maxsize=32)
def _cached_pubkey_point(pubkey_hex: str) -> tuple[int, int]:
    return decompress_pubkey(pubkey_hex)


def _dp_bits_for_width(width: int) -> int:
    return optimal_dp_bits(width)


def _step(
    pos: tuple[int, int],
    dist: int,
    jumps: tuple[int, ...],
    jump_pts: tuple[tuple[int, int] | None, ...],
) -> tuple[tuple[int, int] | None, int]:
    idx = pos[0] & _JUMP_MASK
    j = jumps[idx]
    jp = jump_pts[idx]
    if jp is None:
        return None, dist
    return point_add(pos, jp), (dist + j) % N


def _is_dp(x: int, dp_bits: int) -> bool:
    return (x >> (256 - dp_bits)) == 0


def _x_key(x: int, use_negation: bool) -> int:
    if use_negation:
        return dp_storage_key(min(x, P - x))
    return dp_storage_key(x)


def recommended_steps(range_min: int, range_max: int) -> int:
    width = max(1, range_max - range_min + 1)
    ops = 2.08 * math.sqrt(width)
    return int(max(500_000, min(ops * 2.5, 300_000_000)))


def pollard_kangaroo(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    *,
    dp_bits: int | None = None,
    max_wild_steps: int | None = None,
    tame_kangaroos: int = 8,
    seed: int = 0,
) -> KangarooResult | None:
    if max_wild_steps is None:
        max_wild_steps = recommended_steps(range_min, range_max)
    return pollard_kangaroo_fast(
        pubkey_hex,
        range_min,
        range_max,
        dp_bits=dp_bits,
        max_wild_steps=max_wild_steps,
        tame_kangaroos=tame_kangaroos,
        seed=seed,
        use_negation=True,
    )


def _kangaroo_count(width: int) -> int:
    """Scale herd size with interval width for better DP coverage."""
    root = max(1, int(math.isqrt(width)))
    return min(128, max(16, root // 4096))


def pollard_kangaroo_fast(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    *,
    dp_bits: int | None = None,
    max_wild_steps: int = 50_000_000,
    tame_kangaroos: int = 8,
    seed: int = 0,
    use_negation: bool = True,
) -> KangarooResult | None:
    if range_min > range_max:
        return None
    if range_min == range_max:
        k = range_min
        if scalar_mul(k) == _cached_pubkey_point(pubkey_hex):
            return KangarooResult(k, range_min, range_max, 1, 0, 0)
        return None

    width = range_max - range_min + 1
    dp_bits = dp_bits if dp_bits is not None else _dp_bits_for_width(width)
    q = _cached_pubkey_point(pubkey_hex)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    if tame_kangaroos <= 8:
        tame_kangaroos = _kangaroo_count(width)
    sqrt_w = max(1, int(math.isqrt(width)))
    tame_steps = min(max_wild_steps // 2, max(100_000, sqrt_w * 24))

    tame: dict[int, int] = {}
    for _ in range(tame_kangaroos):
        offset = rng.randrange(0, width)
        dist = offset
        pos = scalar_mul(range_min + offset)
        if pos is None:
            continue
        for _ in range(tame_steps):
            x = pos[0]
            if _is_dp(x, dp_bits):
                tame.setdefault(_x_key(x, use_negation), dist)
            pos, dist = _step(pos, dist, jumps, jump_pts)
            if pos is None:
                break

    tame_hits = len(tame)
    if not tame:
        return None

    for _ in range(tame_kangaroos):
        dist_w = rng.randrange(0, width)
        pos_w = point_add(q, scalar_mul(dist_w))
        if pos_w is None:
            continue
        for hop in range(1, max_wild_steps + 1):
            x = pos_w[0]
            if _is_dp(x, dp_bits):
                tame_dist = tame.get(_x_key(x, use_negation))
                if tame_dist is not None:
                    k = (range_min + tame_dist - dist_w) % N
                    if range_min <= k <= range_max and verify_private_key(k, pubkey_hex):
                        return KangarooResult(
                            private_key=k,
                            range_min=range_min,
                            range_max=range_max,
                            tame_hits=tame_hits,
                            wild_hops=hop,
                            dp_bits=dp_bits,
                        )
            pos_w, dist_w = _step(pos_w, dist_w, jumps, jump_pts)
            if pos_w is None:
                break

    return None


def phase2_delta2_kangaroo(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    max_steps: int = 2_000_000,
    seed: int = 0,
) -> int:
    """Phase 2: Δ2 estimate from cube-root + feasibility probes."""
    from .ctheory import estimate_delta2

    base = r2**3 + c2 * r2**2
    limit = r2 * r2
    if limit <= 0:
        return 0

    def feasible(d2: int) -> bool:
        if d2 < 0 or d2 >= limit:
            return False
        r1 = base + d2
        r1c = r1**3
        max_k = r1c + 2 * r1 * r1 + (r1 * r1 - 1)
        return not (max_k < k_lo or r1c > k_hi)

    guess = estimate_delta2(r2, c2, k_lo, k_hi)
    for probe in (guess, 0, guess // 2, guess + limit // 4):
        if feasible(probe):
            return max(0, min(limit - 1, probe))

    return max(0, min(limit - 1, guess))


warmup_kangaroo()
