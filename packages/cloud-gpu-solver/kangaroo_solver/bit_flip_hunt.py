"""
Alternative bit-flip search strategies for address-only puzzle tiers.

Methods (distinct from "flip from key=1"):
  1. gray_range   — Gray-code walk from range_min
  2. gray_anchor  — Gray offset from LOW71 / TRAILING
  3. bfs_seed     — BFS Hamming ball from seed (range_min, LOW71, k_{n-1})
  4. prev_xor     — k_{n-1} XOR single-bit masks crossing into target range
  5. trailing_mask — flip only bit positions where TRAILING_138 has 1s
  6. fused_d1     — flip bits in D1 around FUSED-derived R1 (C-Theory)
"""

from __future__ import annotations

import hashlib
import math
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Iterator

from .ctheory import TRAILING_138, fused_r2, puzzle_bounded_d1
from .puzzle_db import PuzzleTarget, get_puzzle, load_puzzles
from .secp256k1 import G, N, compress_pubkey, point_add, scalar_mul

LOW71 = TRAILING_138 & ((1 << 71) - 1)


def gray(n: int) -> int:
    return n ^ (n >> 1)


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def hash160_from_priv(k: int) -> bytes:
    pt = scalar_mul(k, G)
    if pt is None:
        return b""
    comp = bytes.fromhex(compress_pubkey(pt))
    return ripemd160(hashlib.sha256(comp).digest())


def check_target(k: int, target_h160: bytes) -> bool:
    return hash160_from_priv(k) == target_h160


@dataclass(frozen=True)
class FlipMethod:
    name: str
    description: str


METHODS = {
    "gray_range": FlipMethod(
        "gray_range",
        "k = range_min + gray(i); reflected Gray walk from puzzle floor",
    ),
    "gray_anchor": FlipMethod(
        "gray_anchor",
        "k = anchor + gray(i); Gray offsets from LOW71",
    ),
    "bfs_range_min": FlipMethod(
        "bfs_range_min",
        "BFS single-bit flips from 2^(N-1) within puzzle range",
    ),
    "bfs_low71": FlipMethod(
        "bfs_low71",
        "BFS bit flips from LOW71 (TRAILING low 71 bits)",
    ),
    "bfs_prev_key": FlipMethod(
        "bfs_prev_key",
        "BFS from k_{n-1} | 2^(N-1) (cross-range boundary lift)",
    ),
    "trailing_mask": FlipMethod(
        "trailing_mask",
        "anchor XOR submask of TRAILING_138 (flip TRAILING-one bits only)",
    ),
    "fused_d1_flip": FlipMethod(
        "fused_d1_flip",
        "k = R1³+C1·R1²+D1; flip bits in D1 around puzzle midpoint",
    ),
}


def iter_gray_range(lo: int, hi: int, *, limit: int) -> Iterator[int]:
    width = hi - lo + 1
    for i in range(min(limit, width)):
        k = lo + gray(i)
        if lo <= k <= hi:
            yield k


def iter_gray_anchor(anchor: int, lo: int, hi: int, *, limit: int) -> Iterator[int]:
    for i in range(limit):
        k = anchor + gray(i)
        if lo <= k <= hi:
            yield k
        k = anchor - gray(i)
        if lo <= k <= hi:
            yield k


def iter_bfs_flips(
    seed: int,
    lo: int,
    hi: int,
    *,
    max_depth: int,
    limit: int,
) -> Iterator[int]:
    """BFS Hamming-ball from seed; only emit keys inside [lo, hi]."""
    if seed < 0 or seed >= N:
        seed %= N
    seen: set[int] = {seed}
    queue: deque[tuple[int, int]] = deque([(seed, 0)])
    yielded = 0
    bit_cap = hi.bit_length() + 2

    while queue and yielded < limit:
        k, depth = queue.popleft()
        if lo <= k <= hi:
            yield k
            yielded += 1
        if depth >= max_depth:
            continue
        for bit in range(bit_cap):
            k2 = k ^ (1 << bit)
            if k2 <= 0 or k2 >= N:
                continue
            if k2 in seen:
                continue
            seen.add(k2)
            queue.append((k2, depth + 1))


def iter_trailing_mask_flips(anchor: int, lo: int, hi: int, *, limit: int) -> Iterator[int]:
    """anchor XOR submask of TRAILING low-71 bits (capped at limit)."""
    mask_space = TRAILING_138 & ((1 << 71) - 1)
    bits = [i for i in range(71) if (mask_space >> i) & 1]
    if len(bits) > 24:
        # 2^36 is infeasible — only first `limit` submask indices
        max_sub = min(limit, 1 << 20)
    else:
        max_sub = min(limit, 1 << len(bits))
    count = 0
    for sub in range(max_sub):
        if count >= limit:
            return
        k = anchor
        for j, b in enumerate(bits):
            if (sub >> j) & 1:
                k ^= 1 << b
        if lo <= k <= hi:
            yield k
            count += 1


def iter_fused_d1_flips(n: int, lo: int, hi: int, *, max_flip_depth: int, limit: int) -> Iterator[int]:
    """Flip bits in D1 at FUSED R2-derived R1 for each C1."""
    r2 = round(fused_r2(n))
    for c2 in (0, 1, 2):
        r1 = r2**3 + c2 * r2**2
        for c1 in (0, 1, 2):
            d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
            if d1_lo > d1_hi:
                continue
            mid = (d1_lo + d1_hi) // 2
            base = r1**3 + c1 * r1 * r1
            yield from iter_bfs_flips(
                base + mid,
                lo,
                hi,
                max_depth=max_flip_depth,
                limit=max(1, limit // 9),
            )


def method_iterator(
    name: str,
    target: PuzzleTarget,
    *,
    limit: int,
    max_depth: int = 12,
) -> Iterator[int]:
    lo, hi = target.range_min, target.range_max
    n = target.number

    if name == "gray_range":
        return iter_gray_range(lo, hi, limit=limit)
    if name == "gray_anchor":
        anchor = LOW71 if lo <= LOW71 <= hi else lo
        return iter_gray_anchor(anchor, lo, hi, limit=limit)
    if name == "bfs_range_min":
        return iter_bfs_flips(lo, lo, hi, max_depth=max_depth, limit=limit)
    if name == "bfs_low71":
        anchor = LOW71 if lo <= LOW71 <= hi else lo
        return iter_bfs_flips(anchor, lo, hi, max_depth=max_depth, limit=limit)
    if name == "bfs_prev_key":
        prev = get_puzzle(n - 1)
        if prev and prev.private_key:
            kp = int(prev.private_key, 16)
            # Lift into target range: set bit (n-1) to cross boundary
            seed = kp | (1 << (n - 1))
            if seed < lo:
                seed = lo
            return iter_bfs_flips(seed, lo, hi, max_depth=max_depth, limit=limit)
        return iter(())  # noqa: E701
    if name == "trailing_mask":
        anchor = LOW71 if lo <= LOW71 <= hi else lo
        return iter_trailing_mask_flips(anchor, lo, hi, limit=limit)
    if name == "fused_d1_flip":
        return iter_fused_d1_flips(n, lo, hi, max_flip_depth=max_depth, limit=limit)
    raise ValueError(f"unknown method: {name}")


def inverse_gray(g: int) -> int:
    """Index i such that gray(i) == g."""
    n = g
    mask = n
    while mask:
        mask >>= 1
        n ^= mask
    return n


def gray_reachable(delta: int, limit: int) -> bool:
    """delta == gray(i) for some i < limit."""
    if delta < 0:
        return False
    idx = inverse_gray(delta)
    return idx < limit


def bfs_reachable(seed: int, target: int, max_depth: int) -> bool:
    """Hamming distance <= max_depth suffices for bit-flip BFS."""
    return (seed ^ target).bit_count() <= max_depth


def trailing_mask_reachable(anchor: int, target: int) -> bool:
    diff = anchor ^ target
    mask_space = TRAILING_138 & ((1 << 71) - 1)
    return (diff & ~mask_space) == 0


def backtest_method(
    name: str,
    *,
    min_n: int = 4,
    max_n: int = 70,
    limit_per_puzzle: int = 50_000,
    max_depth: int = 12,
) -> dict:
    """
    For each solved puzzle, check if method would hit true k within budget
    (analytic reachability — no EC).
    """
    hits: list[int] = []
    misses: list[int] = []
    skipped: list[int] = []

    for p in load_puzzles():
        if not p.private_key or p.number < min_n or p.number > max_n:
            continue
        k_true = int(p.private_key, 16)
        lo, hi = p.range_min, p.range_max
        n = p.number
        found = False

        if name == "gray_range":
            delta = k_true - lo
            found = 0 <= delta and gray_reachable(delta, limit_per_puzzle)
        elif name == "gray_anchor":
            anchor = LOW71 if lo <= LOW71 <= hi else lo
            found = (
                gray_reachable(k_true - anchor, limit_per_puzzle)
                or gray_reachable(anchor - k_true, limit_per_puzzle)
            )
        elif name == "bfs_range_min":
            found = bfs_reachable(lo, k_true, max_depth)
        elif name == "bfs_low71":
            anchor = LOW71 if lo <= LOW71 <= hi else lo
            found = bfs_reachable(anchor, k_true, max_depth)
        elif name == "bfs_prev_key":
            prev = get_puzzle(n - 1)
            if prev and prev.private_key:
                kp = int(prev.private_key, 16)
                seed = kp | (1 << (n - 1))
                if seed < lo:
                    seed = lo
                found = bfs_reachable(seed, k_true, max_depth)
            else:
                skipped.append(n)
                continue
        elif name == "trailing_mask":
            anchor = LOW71 if lo <= LOW71 <= hi else lo
            found = trailing_mask_reachable(anchor, k_true)
        elif name == "fused_d1_flip":
            r2 = round(fused_r2(n))
            for c2 in (0, 1, 2):
                r1 = r2**3 + c2 * r2**2
                for c1 in (0, 1, 2):
                    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
                    if d1_lo <= d1_hi and d1_lo <= (k_true - r1**3 - c1*r1*r1) <= d1_hi:
                        mid = (d1_lo + d1_hi) // 2
                        d1_true = k_true - r1**3 - c1 * r1 * r1
                        if bfs_reachable(mid + r1**3 + c1*r1*r1, k_true, max_depth):
                            found = True
                            break
                if found:
                    break
        else:
            raise ValueError(f"unknown method: {name}")

        if found:
            hits.append(n)
        else:
            misses.append(n)

    return {
        "method": name,
        "hits": hits,
        "misses": misses,
        "skipped": skipped,
        "hit_rate": f"{len(hits)}/{len(hits) + len(misses)}",
    }


def hunt_address(
    target: PuzzleTarget,
    methods: list[str],
    *,
    limit_per_method: int = 500_000,
    max_depth: int = 14,
    progress: bool = True,
) -> dict:
    """Run bit-flip methods against an address-only puzzle."""
    h160 = bytes.fromhex(target.hash160)
    results: list[dict] = []

    for name in methods:
        checked = 0
        hit: int | None = None
        t0 = time.time()
        for k in method_iterator(name, target, limit=limit_per_method, max_depth=max_depth):
            checked += 1
            if check_target(k, h160):
                hit = k
                break
            if progress and checked % 25_000 == 0:
                rate = checked / max(time.time() - t0, 1e-6)
                print(f"  [{name}] {checked:,} ({rate:,.0f}/s)", flush=True)
        elapsed = time.time() - t0
        results.append({
            "method": name,
            "checked": checked,
            "elapsed_s": round(elapsed, 2),
            "hit": hex(hit) if hit else None,
        })
        if hit is not None:
            return {
                "puzzle": target.number,
                "solved": True,
                "key": hit,
                "method": name,
                "results": results,
            }

    return {"puzzle": target.number, "solved": False, "results": results}


def ball_size(bits: int, depth: int) -> int:
    return sum(math.comb(bits, i) for i in range(depth + 1))
