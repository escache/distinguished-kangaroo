#!/usr/bin/env python3
"""Hunt Block 1 wallet key w via BSGS (small ranges) and Pollard kangaroo."""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

from kangaroo_solver.block1 import (
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    recover_signer_private_key,
    trailing_bit_range,
)
from kangaroo_solver.kangaroo import pollard_kangaroo
from kangaroo_solver.secp256k1 import N, decompress_pubkey, point_add, scalar_mul, verify_private_key

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F


def bsgs(pub_hex: str, lo: int, hi: int) -> int | None:
    """Baby-step giant-step for interval [lo, hi]."""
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

    # Q - lo*G = i*m*G + j*G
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

        if bits <= 60:
            t0 = time.time()
            steps = min(500_000_000, max(10_000_000, int(width**0.5) * 80))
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
    p = argparse.ArgumentParser(description="Hunt Block 1 private key")
    p.add_argument("--max-bits", type=int, default=52, help="Max window size to search")
    p.add_argument("--full-trailing", action="store_true", help="Include 66-bit trailing window")
    p.add_argument("--trailing-only", action="store_true", help="Only search trailing-centered windows")
    args = p.parse_args()

    pub = PUBLIC_KEY_COMPRESSED
    center = TRAILING_138 % N
    ranges: list[tuple[str, int, int]] = []

    if not args.trailing_only:
        for b in range(16, min(args.max_bits, 40) + 1):
            lo, hi = 1 << (b - 1), (1 << b) - 1
            ranges.append((f"low-{b}bit", lo, hi))

    for b in range(32, args.max_bits + 1, 4):
        half = 1 << (b - 1)
        lo = max(1, center - half)
        hi = min(N - 1, center + half - 1)
        ranges.append((f"trailing±{b}bit", lo, hi))

    if args.full_trailing:
        lo, hi = trailing_bit_range(66)
        ranges.append(("trailing-66bit", lo, hi))

    print("Block 1 ECDLP hunt", flush=True)
    print(f"Target R: {pub}", flush=True)
    print(f"Trailing center: {center:#x} ({center.bit_length()} bits)", flush=True)

    w = try_ranges(pub, ranges)
    if not w:
        print("\nNo key in searched ranges.", flush=True)
        print("Next: GPU kangaroo on output/block1_kangaroo.txt (~2^128 for full range).", flush=True)
        return 1

    d = recover_signer_private_key(w)
    print("\n*** FOUND Block 1 wallet key w ***", flush=True)
    print(f"  w = {w:#x}", flush=True)
    print(f"  d = {d:#x}", flush=True)
    print(f"  w*G == R: {verify_private_key(w, pub)}", flush=True)
    print(f"  d*G == P: {verify_private_key(d, SIGNER_PUBLIC_KEY)}", flush=True)

    out = Path("output/solution_block1.txt")
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"wallet_private_key={w:064x}\nsigner_private_key={d:064x}\n")
    print(f"Saved {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
