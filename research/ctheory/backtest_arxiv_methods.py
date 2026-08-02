#!/usr/bin/env python3
"""
arXiv / ePrint ECDSA misuse methods — synthetic validation.

Usage:
  python3 research/ctheory/backtest_arxiv_methods.py
  python3 research/ctheory/backtest_arxiv_methods.py --list-methods
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.arxiv_methods import (  # noqa: E402
    list_methods,
    run_synthetic_backtest,
)

OUT_JSON = ROOT / "output" / "arxiv_methods_backtest.json"
OUT_MD = ROOT / "output" / "arxiv_methods_backtest.md"


def format_report(data: dict) -> str:
    lines = [
        "# arXiv ECDSA misuse methods — synthetic backtest",
        "",
        f"Test type: {data['test_type']}. "
        f"Successes: {data['success_count']}/{len(data['results'])}.",
        "",
        data.get("puzzle_hunt_note", ""),
        "",
        "## Methods",
        "",
        "| Method | Tier | Applicable | Success | Min sigs | Reference |",
        "|--------|------|------------|---------|----------|-----------|",
    ]
    for mid, s in data["summary"].items():
        ref = s["arxiv_ref"][:50] + ("…" if len(s["arxiv_ref"]) > 50 else "")
        lines.append(
            f"| `{mid}` | {s['tier']} | {s['applicable']} | {s['success']} | "
            f"{s['min_signatures']} | {ref} |"
        )
    lines.extend([
        "",
        "## Reproducible commands",
        "",
        "```bash",
        "python3 research/ctheory/backtest_arxiv_methods.py",
        "python3 -m pytest tests/test_ecdsa_affine_nonce.py -q",
        "```",
        "",
        "## Primary reference",
        "",
        "- Gilchrist, Buchanan & Finlow-Bates, "
        "[Breaking ECDSA with Two Affinely Related Nonces](https://arxiv.org/abs/2504.13737)",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="arXiv ECDSA misuse synthetic backtest")
    ap.add_argument("--list-methods", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    ap.add_argument("--markdown", type=Path, default=OUT_MD)
    args = ap.parse_args()

    if args.list_methods:
        for row in list_methods():
            print(f"{row['id']:28} tier={row['tier']}  sigs≥{row['min_signatures']}")
            print(f"  {row['arxiv_ref']}\n")
        return 0

    data = run_synthetic_backtest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2))
    args.markdown.write_text(format_report(data))
    print(f"Wrote {args.output}")
    print(f"Wrote {args.markdown}")
    for mid, s in data["summary"].items():
        print(f"  {mid}: applicable={s['applicable']} success={s['success']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
