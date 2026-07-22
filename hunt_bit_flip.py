#!/usr/bin/env python3
"""
Try alternative bit-flip hunt methods on address-only puzzles.

  python3 hunt_bit_flip.py --backtest              # corpus LOO-style hit rate
  python3 hunt_bit_flip.py --puzzle 71             # hunt #71 (all methods)
  python3 hunt_bit_flip.py --puzzle 71 --method bfs_low71 --limit 2000000
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from kangaroo_solver.bit_flip_hunt import METHODS, backtest_method, hunt_address
from kangaroo_solver.puzzle_db import get_puzzle


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backtest", action="store_true", help="Test all methods on solved keys")
    ap.add_argument("--puzzle", type=int, default=71)
    ap.add_argument("--method", action="append", dest="methods", help="Method id (repeatable)")
    ap.add_argument("--limit", type=int, default=500_000, help="Max candidates per method")
    ap.add_argument("--max-depth", type=int, default=14, help="BFS flip depth")
    ap.add_argument("-o", type=Path, default=Path("output/bit_flip_hunt.json"))
    args = ap.parse_args()

    method_names = args.methods or list(METHODS.keys())

    if args.backtest:
        print("# Bit-flip method backtest (solved puzzles #4–#70)\n")
        rows = []
        for name in method_names:
            t0 = time.time()
            row = backtest_method(
                name,
                min_n=4,
                max_n=70,
                limit_per_puzzle=min(args.limit, 100_000),
                max_depth=args.max_depth,
            )
            row["elapsed_s"] = round(time.time() - t0, 2)
            rows.append(row)
            print(
                f"  {name:18s}  hits {row['hit_rate']:8s}  "
                f"skipped={len(row['skipped'])}  ({row['elapsed_s']}s)"
            )
        out = {"backtest": rows, "methods": {k: v.description for k, v in METHODS.items()}}
        args.o.parent.mkdir(parents=True, exist_ok=True)
        args.o.write_text(json.dumps(out, indent=2))
        print(f"\nWrote {args.o}")
        return 0

    target = get_puzzle(args.puzzle)
    if not target:
        print(f"puzzle #{args.puzzle} not found", file=sys.stderr)
        return 1
    if target.solved:
        print(f"puzzle #{args.puzzle} already solved", file=sys.stderr)
        return 0

    print(f"Puzzle #{args.puzzle}  address={target.address}")
    print(f"Methods: {', '.join(method_names)}  limit={args.limit:,}  depth={args.max_depth}")
    t0 = time.time()
    result = hunt_address(
        target,
        method_names,
        limit_per_method=args.limit,
        max_depth=args.max_depth,
    )
    result["elapsed_s"] = round(time.time() - t0, 2)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(json.dumps(result, indent=2))

    for r in result["results"]:
        status = "HIT " + r["hit"] if r["hit"] else "miss"
        print(f"  {r['method']:18s}  checked={r['checked']:,}  {status}")

    if result.get("solved"):
        out = Path(f"output/solution_puzzle{args.puzzle}.txt")
        out.write_text(
            f"puzzle={args.puzzle}\nprivate_key={result['key']:064x}\n"
            f"method={result['method']}\n"
        )
        print(f"\n*** SOLVED #{args.puzzle} via {result['method']} ***")
        print(f"Saved {out}")
        return 0

    print(f"\nNo hit ({result['elapsed_s']}s). Wrote {args.o}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
