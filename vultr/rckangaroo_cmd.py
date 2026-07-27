#!/usr/bin/env python3
"""Emit RCKangaroo or PSCKangaroo command line for a kangaroo config file."""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path


def bit_range(lo: int, hi: int) -> int:
    width = hi - lo + 1
    if width <= 1:
        return 1
    return max(32, min(170, int(math.ceil(math.log2(width)))))


def dp_bits(bits: int, solver: str) -> int:
    # Heuristic: ~half log2(range), clamped to RCKangaroo limits.
    # PSCKangaroo supports dp up to 60, so keep the same heuristic for now.
    max_dp = 60 if solver == "psckangaroo" else 24
    return max(14, min(max_dp, bits // 4))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("config_txt", type=Path)
    ap.add_argument("--solver", default="rckangaroo", choices=["rckangaroo", "psckangaroo"])
    ap.add_argument("--gpu", default="", help='GPU index, e.g. "0" (PSCKangaroo default: 0)')
    ap.add_argument("--ramlimit", type=int, default=0, help="PSCKangaroo RAM limit in GB (0=omit)")
    ap.add_argument("--dp", type=int, default=0, help="Override DP bits")
    ap.add_argument("--max", type=float, default=0, help="RCKangaroo -max multiplier (0=omit)")
    args = ap.parse_args()

    lines = args.config_txt.read_text().strip().splitlines()
    if len(lines) < 3:
        print("bad config", file=sys.stderr)
        return 1

    d1_lo = int(lines[0], 16)
    d1_hi = int(lines[1], 16)
    pubkey = lines[2].strip()

    bits = bit_range(d1_lo, d1_hi)
    dp = args.dp if args.dp > 0 else dp_bits(bits, args.solver)

    binary = args.solver
    gpu = args.gpu
    if args.solver == "psckangaroo" and not gpu:
        gpu = os.environ.get("PSCKANGAROO_GPU", "0")

    parts = [
        binary,
        f"-dp {dp}",
        f"-range {bits}",
        f"-start {d1_lo:x}",
        f"-pubkey {pubkey}",
    ]
    if gpu:
        parts.append(f"-gpu {gpu}")
    if args.solver == "psckangaroo":
        ramlimit = args.ramlimit
        if ramlimit <= 0:
            try:
                ramlimit = int(os.environ.get("PSCKANGAROO_RAMLIMIT", "4"))
            except ValueError:
                ramlimit = 4
        parts.append(f"-ramlimit {ramlimit}")
        # v59+ concurrent mode is the recommended default for speed/stability.
        parts.append("-concurrent 1")
        parts.append("-wwbuffer 5")
    else:
        if args.max > 0:
            parts.append(f"-max {args.max}")

    print(" ".join(parts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
