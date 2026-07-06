#!/usr/bin/env python3
"""Emit RCKangaroo command line for a Phase-3 config file."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path


def bit_range(lo: int, hi: int) -> int:
    width = hi - lo + 1
    if width <= 1:
        return 1
    return max(32, min(170, int(math.ceil(math.log2(width)))))


def dp_bits(bits: int) -> int:
    # Heuristic: ~half log2(range), clamped to RCKangaroo limits
    return max(14, min(24, bits // 4))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("config_txt", type=Path)
    ap.add_argument("--gpu", default="", help='RCKangaroo -gpu arg, e.g. "0" or "0123"')
    ap.add_argument("--max", type=float, default=0, help="Optional -max multiplier (0=omit)")
    args = ap.parse_args()

    lines = args.config_txt.read_text().strip().splitlines()
    if len(lines) < 3:
        print("bad config", file=sys.stderr)
        return 1

    d1_lo = int(lines[0], 16)
    d1_hi = int(lines[1], 16)
    pubkey = lines[2].strip()

    bits = bit_range(d1_lo, d1_hi)
    dp = dp_bits(bits)

    parts = [
        "rckangaroo",
        f"-dp {dp}",
        f"-range {bits}",
        f"-start {d1_lo:x}",
        f"-pubkey {pubkey}",
    ]
    if args.gpu:
        parts.append(f'-gpu {args.gpu}')
    if args.max > 0:
        parts.append(f"-max {args.max}")

    print(" ".join(parts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
