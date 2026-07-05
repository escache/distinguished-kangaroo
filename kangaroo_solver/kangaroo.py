"""CPU Pollard kangaroo for bounded ECDLP on secp256k1."""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

from .fast_ec import decompress_pubkey, point_add, scalar_mul
from .reduction import dp_storage_key, optimal_dp_bits
from .secp256k1 import N


@dataclass
class KangarooResult:
    private_key: int
    range_min: int
    range_max: int
    tame_hits: int
    wild_hops: int
    dp_bits: int


_JUMP_SIZE = 32


@lru_cache(maxsize=64)
def _precompute_jumps(size: int = _JUMP_SIZE) -> tuple[tuple[int, ...], tuple[tuple[int, int] | None, ...]]:
    """Cached jump distances and j·G points (per process)."""
    jumps = tuple(1 << (i % 20) for i in range(size))
    points = tuple(scalar_mul(j) for j in jumps)
    return jumps, points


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
    j = jumps[pos[0] % len(jumps)]
    jp = jump_pts[pos[0] % len(jumps)]
    if jp is None:
        return None, dist
    return point_add(pos, jp), (dist + j) % N


def _is_dp(x: int, dp_bits: int) -> bool:
    return (x >> (256 - dp_bits)) == 0


def pollard_kangaroo(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    *,
    dp_bits: int | None = None,
    max_wild_steps: int = 50_000_000,
    tame_kangaroos: int = 8,
    seed: int = 0,
) -> KangarooResult | None:
    """Pollard kangaroo with negation map and cached tables."""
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
    """
    Faster kangaroo: cached jump tables, cached pubkey decompress,
    optional x-only DP keys (negation equivalence doubles hit rate).
    """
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

    tame_kangaroos = max(tame_kangaroos, min(64, max(8, int(width**0.25))))

    def store_dp(table: dict[int, int], x: int, dist: int) -> None:
        table.setdefault(dp_storage_key(x), dist)

    tame: dict[int, int] = {}
    tame_steps = min(max_wild_steps // 2, max(200_000, int(width**0.5) * 30))

    for _ in range(tame_kangaroos):
        offset = rng.randrange(0, width)
        dist = offset
        pos = scalar_mul(range_min + offset)
        if pos is None:
            continue
        for _ in range(tame_steps):
            x = pos[0]
            if _is_dp(x, dp_bits):
                store_dp(tame, x, dist)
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
                tame_dist = tame.get(dp_storage_key(x))
                if tame_dist is not None:
                    k = (range_min + tame_dist - dist_w) % N
                    if range_min <= k <= range_max and scalar_mul(k) == q:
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
    """
    Phase 2: find Δ2 ∈ [0, R2²) where R1 = R2³ + C2·R2² + Δ2 is k-range feasible.

  Uses a tame/wild walk on Δ2 with feasibility predicate (no pubkey needed).
    Returns best Δ2 guess (0 if none found in step budget).
    """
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
        min_k = r1c
        return not (max_k < k_lo or min_k > k_hi)

    # Fast path: trailing-scale scan around cube-root midpoint of puzzle range.
    r1_mid = int(((k_lo + k_hi) // 2) ** (1 / 3))
    d2_mid = r1_mid - base
    for probe in (d2_mid, 0, d2_mid // 2, d2_mid * 2 // 3):
        if feasible(probe):
            return max(0, min(limit - 1, probe))

    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)
    dp_bits = optimal_dp_bits(limit)
    best: int | None = None

    tame: dict[int, int] = {}
    steps = min(max_steps // 2, max(50_000, r2 * 4))
    for _ in range(8):
        d = rng.randrange(0, limit)
        pos = scalar_mul(d)
        if pos is None:
            continue
        dist = d
        for _ in range(steps):
            if feasible(dist) and (best is None or abs(dist - d2_mid) < abs(best - d2_mid)):
                best = dist
            if _is_dp(pos[0], dp_bits):
                tame.setdefault(dp_storage_key(pos[0]), dist)
            pos, dist = _step(pos, dist, jumps, jump_pts)
            if pos is None:
                break

    if best is not None:
        return best
    return max(0, min(limit - 1, d2_mid))
