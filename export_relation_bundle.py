#!/usr/bin/env python3
"""Export L3 relation_bundle.json from the DP binary artifact."""

from __future__ import annotations

import argparse
from pathlib import Path

from kangaroo_solver.relation_bundle import export_relation_bundle


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path("data/original_binary_input.txt"),
    )
    ap.add_argument("-o", type=Path, default=Path("output/relation_bundle.json"))
    ap.add_argument("--puzzle", type=int, default=135)
    args = ap.parse_args()

    if not args.input.is_file():
        raise SystemExit(f"input not found: {args.input}")

    bundle = export_relation_bundle(args.input, args.o, puzzle_n=args.puzzle)
    print(f"Exported relation bundle → {args.o}")
    print(f"  dp_points={len(bundle['dp_points'])}  trailing_verify={bundle['verify']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
