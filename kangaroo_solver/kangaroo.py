"""CPU Pollard kangaroo for bounded ECDLP on secp256k1."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .reduction import dp_storage_key, optimal_dp_bits
from .secp256k1 import N, decompress_pubkey, point_add, scalar_mul


@dataclass
class KangarooResult:
    private_key: int
    range_min: int
    range_max: int
    tame_hits: int
    wild_hops: int
    dp_bits: int


def _jump_table(size: int = 32) -> list[int]:
    return [1 << (i % 20) for i in range(size)]


def _dp_bits_for_width(width: int) -> int:
    return optimal_dp_bits(width)


def _precompute_jumps(size: int = 32) -> tuple[list[int], list[tuple[int, int] | None]]:
    """Return (jump distances, jump points j·G) for fast kangaroo steps."""
    jumps = _jump_table(size)
    points = [scalar_mul(j) for j in jumps]
    return jumps, points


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
    """
    JeanLucPons-style: k = range_min + tame_dist - wild_dist (mod n).
    Multiple tame kangaroos sample [range_min, range_max]; wild walks from Q.
    """
    if range_min >= range_max:
        return None

    return pollard_kangaroo_fast(
        pubkey_hex,
        range_min,
        range_max,
        dp_bits=dp_bits,
        max_wild_steps=max_wild_steps,
        tame_kangaroos=tame_kangaroos,
        seed=seed,
        use_negation=False,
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
    Faster kangaroo: precomputed jump points, optional x-only DP keys (negation equiv).
    """
    if range_min >= range_max:
        return None

    width = range_max - range_min + 1
    dp_bits = dp_bits if dp_bits is not None else _dp_bits_for_width(width)
    q = decompress_pubkey(pubkey_hex)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    # Scale tame herd with √width (capped for memory).
    tame_kangaroos = max(tame_kangaroos, min(64, max(8, int(width**0.25))))

    def dp_key(x: int) -> int:
        return dp_storage_key(x)

    tame: dict[int, int] = {}

    tame_steps = min(max_wild_steps // 2, max(200_000, int(width**0.5) * 30))
    for _ in range(tame_kangaroos):
        offset = rng.randrange(0, width)
        dist = offset
        pos = scalar_mul(range_min + offset)
        if pos is None:
            continue
        for _ in range(tame_steps):
            if (pos[0] >> (256 - dp_bits)) == 0:
                tame.setdefault(dp_key(pos[0]), dist)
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
            if (pos_w[0] >> (256 - dp_bits)) == 0:
                tame_dist = tame.get(dp_key(pos_w[0]))
                if tame_dist is not None:
                    k = (range_min + tame_dist - dist_w) % N
                    if range_min <= k <= range_max:
                        pt = scalar_mul(k)
                        if pt == q:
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
