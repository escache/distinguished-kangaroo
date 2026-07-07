#!/usr/bin/env python3
"""
Hunt Bitcoin puzzle #71 — address-only target (NO public key on chain).

Cannot use Pollard kangaroo without Q; must derive address from each candidate k.
Full range 2^70 → ~2^70 hash checks (BitCrack class), NOT 2^35.

This script brute-forces sub-windows (e.g. LOW71 ±N bits heuristic).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import G, compress_pubkey, point_add, scalar_mul

TARGET_H160 = bytes.fromhex("f6f5431d25bbf7b12e8add9af5e3475c44a0a5b8")
TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
LOW71 = TRAILING_138 & ((1 << 71) - 1)


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def hash160_pubkey(comp: bytes) -> bytes:
    return ripemd160(hashlib.sha256(comp).digest())


def check_key(k: int) -> bool:
    pt = scalar_mul(k, G)
    if pt is None:
        return False
    comp = bytes.fromhex(compress_pubkey(pt))
    return hash160_pubkey(comp) == TARGET_H160


def scan_range(lo: int, hi: int, label: str) -> int | None:
    width = hi - lo + 1
    bits = width.bit_length() - 1
    print(f"\n[{label}] keys={width:,} (~2^{bits})  lo={lo:#x} hi={hi:#x}", flush=True)
    t0 = time.time()

    # Bootstrap at lo
    pos = scalar_mul(lo, G)
    if pos is None:
        return None
    comp = bytes.fromhex(compress_pubkey(pos))
    if hash160_pubkey(comp) == TARGET_H160:
        return lo

    step_pt = scalar_mul(1, G)
    checked = 1
    report = max(1, width // 20)

    for i in range(1, width):
        pos = point_add(pos, step_pt)
        if pos is None:
            continue
        comp = bytes.fromhex(compress_pubkey(pos))
        if hash160_pubkey(comp) == TARGET_H160:
            k = lo + i
            print(f"  *** HIT k={k:#x} after {i+1} keys ({time.time()-t0:.1f}s)", flush=True)
            return k
        checked += 1
        if checked % report == 0:
            rate = checked / (time.time() - t0)
            print(f"  ... {checked:,}/{width:,} ({100*checked/width:.0f}%) {rate:,.0f} keys/s", flush=True)

    print(f"  miss ({time.time()-t0:.1f}s, {checked/(time.time()-t0):,.0f} keys/s)", flush=True)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window-bits", type=int, default=24, help="Search LOW71 ± 2^(n-1)")
    ap.add_argument("--full-puzzle", action="store_true", help="Full 2^70 range (impractical on CPU)")
    args = ap.parse_args()

    target = get_puzzle(71)
    if not target:
        print("Puzzle #71 not in CSV", file=sys.stderr)
        return 1

    print("Puzzle #71 address hunt (no pubkey → NOT kangaroo)", flush=True)
    print(f"Address: {target.address}", flush=True)
    print(f"Range:   {target.range_min:#x} .. {target.range_max:#x}  (width 2^70)", flush=True)
    print(f"LOW71:   {LOW71:#x}  (in puzzle range: {target.range_min <= LOW71 <= target.range_max})", flush=True)

    ranges: list[tuple[str, int, int]] = []

    if args.full_puzzle:
        ranges.append(("full_puzzle_71", target.range_min, target.range_max))
    else:
        half = 1 << (args.window_bits - 1)
        lo = max(target.range_min, LOW71 - half)
        hi = min(target.range_max, LOW71 + half - 1)
        ranges.append((f"LOW71±{args.window_bits}b", lo, hi))
        # also scan puzzle range edges sample? skip

    for label, lo, hi in ranges:
        k = scan_range(lo, hi, label)
        if k:
            out = Path("output/solution_puzzle71.txt")
            out.write_text(
                f"puzzle=71\nprivate_key={k:064x}\naddress={target.address}\n"
            )
            print(f"\n*** FOUND puzzle #71 key {k:#x} ***", flush=True)
            print(f"Saved {out}", flush=True)
            return 0

    print("\nNo key in searched window.", flush=True)
    print("Full puzzle #71 needs GPU BitCrack/Keyhunt (~2^70), not CPU kangaroo.", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
