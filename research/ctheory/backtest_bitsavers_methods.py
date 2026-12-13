#!/usr/bin/env python3
"""Bitsavers methods corpus backtest and report writer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.bitsavers_methods import list_methods, run_corpus_backtest  # noqa: E402

OUT_JSON = ROOT / "output" / "bitsavers_methods_backtest.json"
OUT_MD = ROOT / "output" / "bitsavers_methods_backtest.md"


def format_report(data: dict) -> str:
    lines = [
        "# Bitsavers methods corpus backtest",
        "",
        f"Keys tested: N≥{data['min_n']} ({data['keys_tested']} puzzles). "
        f"Live kangaroo: {data['run_kangaroo']}.",
        "",
        "## Method summary",
        "",
        "| Method | Tier | Success % | Bitsavers reference |",
        "|--------|------|-----------|---------------------|",
    ]
    for mid, summary in data["summary"].items():
        pct = summary["success_pct"]
        lines.append(
            f"| `{mid}` | {summary['tier']} | {pct if pct is not None else 'report-only'}% | "
            f"{summary['bitsavers_ref'][:70]} |"
        )
    lines.extend(["", "## Analysis measurements", ""])
    for mid, result in data["analysis"].items():
        lines.append(f"### `{mid}`")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(result, indent=2, sort_keys=True))
        lines.append("```")
        lines.append("")
    lines.extend([
        "## Reproducible commands",
        "",
        "```bash",
        "python3 research/ctheory/backtest_bitsavers_methods.py",
        "python3 -m pytest -q tests/test_bitsavers_methods.py",
        "```",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bitsavers methods corpus backtest")
    parser.add_argument("--min-n", type=int, default=1)
    parser.add_argument("--all-keys", action="store_true")
    parser.add_argument("--list-methods", action="store_true")
    parser.add_argument("--smoke-kangaroo", action="store_true",
                        help="record the requested live flag; analysis remains off by default")
    parser.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    parser.add_argument("--markdown", type=Path, default=OUT_MD)
    args = parser.parse_args()
    if args.all_keys:
        args.min_n = 1
    if args.list_methods:
        for row in list_methods():
            print(f"{row['id']:32} tier={row['tier']}  {row['name']}")
            print(f"  {row['bitsavers_ref']}\n  {row['bitsavers_url']}\n")
        return 0
    data = run_corpus_backtest(min_n=args.min_n, run_kangaroo=args.smoke_kangaroo)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2))
    args.markdown.write_text(format_report(data))
    print(f"Wrote {args.output}")
    print(f"Wrote {args.markdown}")
    for mid, summary in data["summary"].items():
        print(f"  {mid}: {summary['success_pct'] if summary['success_pct'] is not None else 'report-only'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
