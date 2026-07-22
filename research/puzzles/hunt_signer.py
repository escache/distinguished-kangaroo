#!/usr/bin/env python3
"""Hunt Aranyn signer key d via BSGS / CPU kangaroo on trailing-centered windows."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from kangaroo_solver.block1 import (
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    recover_wallet_from_signer,
    trailing_bit_range,
)
from hunt_block1 import bsgs, try_ranges
from kangaroo_solver.secp256k1 import N, verify_private_key

def main() -> int:
    p = argparse.ArgumentParser(description="Hunt Aranyn signer private key d")
    p.add_argument("--max-bits", type=int, default=66)
    p.add_argument("--full-trailing", action="store_true")
    p.add_argument("--trailing-only", action="store_true")
    args = p.parse_args()

    pub = SIGNER_PUBLIC_KEY
    center = TRAILING_138 % N
    ranges: list[tuple[str, int, int]] = []

    if not args.trailing_only:
        for b in range(32, args.max_bits + 1, 4):
            half = 1 << (b - 1)
            lo = max(1, center - half)
            hi = min(N - 1, center + half - 1)
            ranges.append((f"trailing±{b}bit", lo, hi))

    if args.full_trailing:
        lo, hi = trailing_bit_range(66)
        ranges.append(("trailing-66bit", lo, hi))

    print("Aranyn signer ECDLP hunt", flush=True)
    print(f"Target P: {pub}", flush=True)
    print(f"Trailing center: {center:#x}", flush=True)

    d = try_ranges(pub, ranges)
    if not d:
        print("\nNo key in searched ranges.", flush=True)
        print("Next: GPU RCKangaroo on output/forward/signer_trailing66_kangaroo.txt", flush=True)
        return 1

    w = recover_wallet_from_signer(d)
    print("\n*** FOUND signer key d ***", flush=True)
    print(f"  d = {d:#x}", flush=True)
    print(f"  w = {w:#x}", flush=True)
    print(f"  d*G == P: {verify_private_key(d, pub)}", flush=True)
    print(f"  w*G == R: {verify_private_key(w, PUBLIC_KEY_COMPRESSED)}", flush=True)

    out = Path("output/solution_signer.txt")
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"signer_private_key={d:064x}\nwallet_private_key={w:064x}\n")
    print(f"Saved {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
