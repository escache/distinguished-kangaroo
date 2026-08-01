#!/usr/bin/env python3
"""
O'Reilly methods corpus backtest — validate literature-derived helpers on solved keys.

Usage:
  python3 research/ctheory/backtest_oreilly_methods.py
  python3 research/ctheory/backtest_oreilly_methods.py --all-keys
  python3 research/ctheory/backtest_oreilly_methods.py --smoke-kangaroo  # slow
  python3 research/ctheory/backtest_oreilly_methods.py --list-methods
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.oreilly_methods import (  # noqa: E402
    list_methods,
    run_corpus_backtest,
)

OUT_JSON = ROOT / "output" / "oreilly_methods_backtest.json"
OUT_MD = ROOT / "output" / "oreilly_methods_backtest.md"


def format_report(data: dict) -> str:
    lines = [
        "# O'Reilly methods corpus backtest",
        "",
        f"Keys tested: N≥{data['min_n']} ({data['keys_tested']} puzzles). "
        f"Live kangaroo: {data['run_kangaroo']}.",
        "",
        "## Method summary",
        "",
        "| Method | Tier | Success % | O'Reilly reference |",
        "|--------|------|-----------|-------------------|",
    ]
    for mid, s in data["summary"].items():
        pct = s.get("success_pct")
        pct_s = f"{pct}%" if pct is not None else "n/a"
        ref = s["oreilly_ref"][:55] + ("…" if len(s["oreilly_ref"]) > 55 else "")
        lines.append(f"| `{mid}` | {s['tier']} | {pct_s} | {ref} |")

    by_band = data.get("by_band", {})
    if by_band:
        lines.extend([
            "",
            "## By puzzle band",
            "",
            "| Band | Keys | pubkey_verify | csp_propagation | glv_decomposition | ctheory_d1 |",
            "|------|------|---------------|-----------------|-------------------|------------|",
        ])
        for label, band in by_band.items():
            m = band.get("methods", {})

            def _pct(k: str) -> str:
                v = m.get(k, {}).get("hit_pct")
                return f"{v}%" if v is not None else "n/a"

            lines.append(
                f"| {label} | {band.get('keys', 0)} | {_pct('pubkey_verify')} | "
                f"{_pct('csp_propagation')} | {_pct('glv_decomposition')} | {_pct('ctheory_d1_interval')} |"
            )

    lines.extend([
        "",
        "## Structural falsifications",
        "",
        f"- MOV: `{data.get('mov_falsification', {}).get('applicable_to_break_ecdlp')}` "
        f"(expected False)",
        f"- Index calculus on E(F_p): "
        f"`{data.get('index_calculus_falsification', {}).get('applicable_to_secp256k1_ecdlp')}` "
        f"(expected False)",
        f"- GLV corpus verify: `{data.get('glv_corpus_verify')}`",
        "",
        "## Reproducible commands",
        "",
        "```bash",
        "python3 research/ctheory/backtest_oreilly_methods.py",
        "python3 -m pytest tests/test_oreilly_methods.py -q",
        "python3 research/ctheory/backtest_joc_methods.py",
        "```",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="O'Reilly methods corpus backtest")
    ap.add_argument("--min-n", type=int, default=1, help="minimum puzzle N (default: all keys)")
    ap.add_argument("--all-keys", action="store_true", help="alias for --min-n 1")
    ap.add_argument(
        "--smoke-kangaroo",
        action="store_true",
        help="run live Pollard kangaroo on narrow bands (slow)",
    )
    ap.add_argument(
        "--csp-summary",
        action="store_true",
        help="include full CSP ordering comparison (slower)",
    )
    ap.add_argument("--list-methods", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    ap.add_argument("--markdown", type=Path, default=OUT_MD)
    args = ap.parse_args()

    if args.all_keys:
        args.min_n = 1

    if args.list_methods:
        for row in list_methods():
            print(f"{row['id']:26} tier={row['tier']}  {row['name']}")
            print(f"  {row['oreilly_ref']}\n")
        return 0

    data = run_corpus_backtest(
        min_n=args.min_n,
        run_kangaroo=args.smoke_kangaroo,
        include_csp_ordering_summary=args.csp_summary,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2))
    args.markdown.write_text(format_report(data))
    print(f"Wrote {args.output}")
    print(f"Wrote {args.markdown}")
    for mid, s in data["summary"].items():
        if s.get("success_pct") is not None:
            print(f"  {mid}: {s['success_pct']}% ({s['success_count']}/{s['applicable_count']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
