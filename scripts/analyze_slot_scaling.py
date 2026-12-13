#!/usr/bin/env python3
"""
Reproduce post-slot min_search_ops_bits scaling from the solved puzzle corpus.

    python3 scripts/analyze_slot_scaling.py
    python3 scripts/analyze_slot_scaling.py --markdown
    python3 scripts/analyze_slot_scaling.py --csv-path data/puzzle_targets.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.slot_scaling import (
    ASYMPTOTIC_OFFSET,
    FLOOR_OPS_BITS,
    ScalingRow,
    check_floor_for_small_n,
)


def collect_rows(csv_path: Path) -> list[ScalingRow]:
    rows: list[ScalingRow] = []
    for p in sorted(load_puzzles(csv_path), key=lambda x: x.number):
        if not p.private_key:
            continue
        rows.append(ScalingRow.from_key(p.number, int(p.private_key, 16)))
    return rows


def run_checks(rows: list[ScalingRow]) -> list[str]:
    failures: list[str] = []
    for row in rows:
        if not check_floor_for_small_n(row.n, row.r1):
            failures.append(
                f"n={row.n}: expected 2M floor (bits={FLOOR_OPS_BITS:.4f}), "
                f"got actual_min_bits={row.actual_min_bits}"
            )
        if row.n > 56 and abs(row.asymptotic_delta) > 0.05:
            failures.append(
                f"n={row.n}: asymptotic delta {row.asymptotic_delta} exceeds 0.05"
            )
    return failures


def format_markdown_table(rows: list[ScalingRow]) -> str:
    lines = [
        "| n | log₂(r1) | n/3 | actual_min_bits | kangaroo_ops_bits | "
        "n/3 + {:.2f} | |Δ| |".format(ASYMPTOTIC_OFFSET),
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in rows:
        lines.append(
            f"| {r.n} | {r.log2_r1} | {r.n_over_3} | {r.actual_min_bits} | "
            f"{r.kangaroo_ops_bits} | {r.asymptotic_estimate} | {abs(r.asymptotic_delta)} |"
        )
    return "\n".join(lines)


def format_text_table(rows: list[ScalingRow]) -> str:
    header = (
        f"{'n':>4} {'log2_r1':>8} {'n/3':>6} {'actual':>8} {'k_ops':>8} "
        f"{'est':>8} {'|delta|':>8}"
    )
    lines = [header, "-" * len(header)]
    for r in rows:
        lines.append(
            f"{r.n:4d} {r.log2_r1:8.2f} {r.n_over_3:6.2f} {r.actual_min_bits:8.2f} "
            f"{r.kangaroo_ops_bits:8.2f} {r.asymptotic_estimate:8.2f} "
            f"{abs(r.asymptotic_delta):8.2f}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze post-slot D1 scaling on corpus")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("data/puzzle_targets.csv"),
        help="puzzle_targets.csv path (default: data/puzzle_targets.csv)",
    )
    parser.add_argument(
        "--markdown",
        action="store_true",
        help="Print markdown table instead of plain text",
    )
    args = parser.parse_args(argv)

    rows = collect_rows(args.csv_path)
    if not rows:
        print("No solved keys found", file=sys.stderr)
        return 1

    print(f"Corpus: {len(rows)} solved keys from {args.csv_path}")
    print(f"Floor: log2(2_000_000) = {FLOOR_OPS_BITS:.4f}; offset = {ASYMPTOTIC_OFFSET:.4f}")
    print()

    if args.markdown:
        print(format_markdown_table(rows))
    else:
        print(format_text_table(rows))

    failures = run_checks(rows)
    if failures:
        print("\nCHECK FAILURES:", file=sys.stderr)
        for msg in failures:
            print(f"  - {msg}", file=sys.stderr)
        return 1

    print(f"\nAll checks passed ({len(rows)} keys).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
