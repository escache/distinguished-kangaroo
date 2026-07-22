#!/usr/bin/env python3
"""Hunt Bitcoin puzzle #135 via BSGS (small) and CPU Pollard kangaroo."""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

from kangaroo_solver.block1 import trailing_bit_range
from kangaroo_solver.kangaroo import pollard_kangaroo
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import N, decompress_pubkey, point_add, scalar_mul, verify_private_key

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F


def bsgs(pub_hex: str, lo: int, hi: int) -> int | None:
    q = decompress_pubkey(pub_hex)
    width = hi - lo + 1
    m = int(math.isqrt(width)) + 1
    if m > 1 << 20:
        return None

    table: dict[int, int] = {}
    pos = None
    for j in range(m):
        if j == 0:
            pos = None
        elif j == 1:
            pos = scalar_mul(1)
        else:
            pos = point_add(pos, scalar_mul(1))
        if pos:
            table[pos[0]] = j

    gamma = scalar_mul(m)
    lo_pt = scalar_mul(lo)
    if gamma is None or lo_pt is None:
        return None

    base = point_add(q, (lo_pt[0], (-lo_pt[1]) % P))
    if base is None:
        return None

    cur = base
    for i in range(m):
        if cur and cur[0] in table:
            j = table[cur[0]]
            k = lo + i * m + j
            if lo <= k <= hi and scalar_mul(k) == q:
                return k
        cur = point_add(cur, (gamma[0], (-gamma[1]) % P))

    return None


def try_ranges(pub: str, ranges: list[tuple[str, int, int]]) -> int | None:
    for label, lo, hi in ranges:
        width = hi - lo + 1
        bits = width.bit_length() - 1
        print(f"\n[{label}] ~2^{bits}  lo={lo:#x} hi={hi:#x}", flush=True)

        if bits <= 40:
            t0 = time.time()
            k = bsgs(pub, lo, hi)
            if k:
                print(f"  BSGS HIT in {time.time()-t0:.1f}s", flush=True)
                return k
            print(f"  BSGS miss ({time.time()-t0:.1f}s)", flush=True)

        if bits <= 68:
            t0 = time.time()
            steps = min(2_000_000_000, max(50_000_000, int(width**0.5) * 100))
            res = pollard_kangaroo(pub, lo, hi, max_wild_steps=steps, seed=lo & 0xFFFFFFFF)
            if res:
                print(
                    f"  KANGAROO HIT ({res.wild_hops} hops, {time.time()-t0:.1f}s)",
                    flush=True,
                )
                return res.private_key
            print(f"  Kangaroo miss ({time.time()-t0:.1f}s)", flush=True)

    return None


def main() -> int:
    p = argparse.ArgumentParser(description="Hunt puzzle #135 private key")
    p.add_argument("--max-bits", type=int, default=66, help="Max window size")
    p.add_argument("--full-trailing", action="store_true", help="Include 66-bit trailing window")
    p.add_argument("--trailing-only", action="store_true", help="Only trailing-centered windows")
    p.add_argument("--full-range", action="store_true", help="Attempt full puzzle range (CPU impractical)")
    args = p.parse_args()

    target = get_puzzle(135)
    if not target or not target.public_key:
        print("Puzzle #135 not found", file=sys.stderr)
        return 1

    pub = target.public_key
    print("Puzzle #135 ECDLP hunt", flush=True)
    print(f"Target: {pub}", flush=True)
    print(f"Address: {target.address}", flush=True)
    print(f"Range: {target.range_min:#x} .. {target.range_max:#x}", flush=True)

    ranges: list[tuple[str, int, int]] = []

    if args.full_trailing:
        lo, hi = trailing_bit_range(66)
        lo = max(lo, target.range_min)
        hi = min(hi, target.range_max)
        ranges.append(("trailing-66bit", lo, hi))

    if not args.trailing_only:
        for b in range(20, min(args.max_bits, 40) + 1, 4):
            half = 1 << (b - 1)
            center = 0x677C41C59A37363851BBA21A2DB1A8EB95 % N
            lo = max(target.range_min, center - half)
            hi = min(target.range_max, center + half - 1)
            ranges.append((f"trailing±{b}bit", lo, hi))
    elif not args.full_trailing:
        for b in range(32, args.max_bits + 1, 4):
            half = 1 << (b - 1)
            center = 0x677C41C59A37363851BBA21A2DB1A8EB95 % N
            lo = max(target.range_min, center - half)
            hi = min(target.range_max, center + half - 1)
            ranges.append((f"trailing±{b}bit", lo, hi))

    if args.full_range:
        ranges.append(("full-135", target.range_min, target.range_max))

    k = try_ranges(pub, ranges)
    if not k:
        print("\nNo key in searched ranges.", flush=True)
        print("Next: RCKangaroo on GPU with output/puzzle135_kangaroo.txt", flush=True)
        return 1

    print("\n*** FOUND puzzle #135 private key ***", flush=True)
    print(f"  k = {k:#x}", flush=True)
    print(f"  verified: {verify_private_key(k, pub)}", flush=True)

    out = Path("output/solution_puzzle135.txt")
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"puzzle=135\nprivate_key={k:064x}\naddress={target.address}\n")
    print(f"Saved {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
