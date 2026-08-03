#!/usr/bin/env python3
"""
JoC methods corpus backtest — validate literature-derived methods on solved keys.

Runs Tier I/II/III applicability checks and per-key metrics (interval DLog, CSP,
hunt planner, synthetic HNP, DDL bounds) without touching the GPU export path.

Usage:
  python3 research/ctheory/backtest_joc_methods.py
  python3 research/ctheory/backtest_joc_methods.py --min-n 105 --tier focus
  python3 research/ctheory/backtest_joc_methods.py --list-methods
  python3 research/ctheory/backtest_joc_methods.py --evaluate-slot 135 \\
      --r2 31341 --c2 0 --delta2 0 --c1 0 --d1-lo 0 --d1-hi 1000000
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.joc_methods import (  # noqa: E402
    evaluate_hunt_slot,
    list_methods,
    run_corpus_backtest,
)

OUT_JSON = ROOT / "output" / "joc_methods_backtest.json"
OUT_MD = ROOT / "output" / "joc_methods_backtest.md"


def format_report(data: dict) -> str:
    lines = [
        "# JoC methods corpus backtest",
        "",
        f"Keys tested: N≥{data['min_n']} ({data['keys_tested']} puzzles). "
        f"Hunt tier={data['tier']}, D₁ preset={data['d1_preset']}.",
        "",
        "## Method summary (full corpus)",
        "",
        "| Method | Tier | Applicable | Success % | JoC reference |",
        "|--------|------|------------|-----------|---------------|",
    ]
    for mid, s in data["summary"].items():
        pct = s.get("success_pct")
        pct_s = f"{pct}%" if pct is not None else "n/a"
        app = "yes" if s["applicability"]["applicable"] else "no"
        ref = s["joc_ref"][:60] + ("…" if len(s["joc_ref"]) > 60 else "")
        lines.append(f"| `{mid}` | {s['tier']} | {app} | {pct_s} | {ref} |")

    by_band = data.get("by_band", {})
    if by_band:
        lines.extend([
            "",
            "## By puzzle band",
            "",
            "| Band | Keys | interval_dlog | csp_slot | hunt_pipeline | Tier I roundtrip |",
            "|------|------|---------------|----------|---------------|------------------|",
        ])
        for label, band in by_band.items():
            m = band.get("methods", {})
            def _pct(mid: str) -> str:
                v = m.get(mid, {}).get("hit_pct")
                return f"{v}%" if v is not None else "n/a"
            lines.append(
                f"| {label} | {band.get('keys', 0)} | {_pct('interval_dlog')} | "
                f"{_pct('csp_slot')} | {_pct('hunt_pipeline')} | "
                f"{band.get('tier_i_roundtrip_pct', 'n/a')}% |"
            )

    reenc = data.get("reencoding_audit", {})
    lines.extend([
        "",
        "## Re-encoding audit (corpus)",
        "",
        f"- Keys: {reenc.get('keys', 'n/a')}",
        f"- Δ₂ entropy grows: {reenc.get('delta2_entropy_grows_pct', 'n/a')}%",
        f"- D₁ entropy grows: {reenc.get('d1_entropy_grows_pct', 'n/a')}%",
        f"- Conclusion: {reenc.get('conclusion', 'see analyze_reencoding_corpus')}",
        "",
        "## EC-HNP synthetic (known-key oracle only)",
        "",
    ])
    hnp = data.get("ec_hnp_synthetic", {})
    lines.append(
        f"- Mean MSB bits to tractable kangaroo: {hnp.get('mean_msb_bits_needed', 'n/a')}"
    )
    lines.append(f"- Note: {hnp.get('note', '')}")
    lines.extend([
        "",
        "## Reproducible commands",
        "",
        "```bash",
        "python3 research/ctheory/backtest_joc_methods.py",
        "python3 research/ctheory/backtest_joc_methods.py --min-n 105  # high-N only",
        "python3 -m pytest tests/test_joc_methods.py -q",
        "python3 research/ctheory/backtest_csp_orderings.py --min-n 105",
        "python3 backtest_hunt_pipeline.py",
        "```",
        "",
        "Pipeline hook: `evaluate_hunt_slot()` in `kangaroo_solver.joc_methods`.",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="JoC methods corpus backtest")
    ap.add_argument("--min-n", type=int, default=1, help="minimum puzzle N (default: 1 = all keys)")
    ap.add_argument(
        "--all-keys",
        action="store_true",
        help="alias for --min-n 1 (full 83-key corpus)",
    )
    ap.add_argument("--tier", default="focus", choices=["minimal", "focus", "quick", "normal", "wide"])
    ap.add_argument(
        "--d1-preset",
        default="high_n_minmax",
        choices=["full", "high_n_minmax", "two_phase_high_n", "puzzle_bounded"],
    )
    ap.add_argument("--r2-pct", type=float, default=0.01)
    ap.add_argument("--list-methods", action="store_true", help="print method registry and exit")
    ap.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    ap.add_argument("--markdown", type=Path, default=OUT_MD)
    ap.add_argument("--evaluate-slot", type=int, metavar="N", help="evaluate one hunt slot for puzzle N")
    ap.add_argument("--r2", type=int)
    ap.add_argument("--c2", type=int)
    ap.add_argument("--delta2", type=int)
    ap.add_argument("--c1", type=int)
    ap.add_argument("--d1-lo", type=int)
    ap.add_argument("--d1-hi", type=int)
    args = ap.parse_args()
    if args.all_keys:
        args.min_n = 1

    if args.list_methods:
        for row in list_methods():
            print(f"{row['id']:22} tier={row['tier']} applicable={row['applicable']}")
            print(f"  {row['joc_ref']}")
            print(f"  {row['reason']}\n")
        return 0

    if args.evaluate_slot is not None:
        for name in ("r2", "c2", "delta2", "c1", "d1_lo", "d1_hi"):
            if getattr(args, name.replace("-", "_")) is None:
                ap.error(f"--evaluate-slot requires --{name}")
        ev = evaluate_hunt_slot(
            args.evaluate_slot,
            r2=args.r2,
            c2=args.c2,
            delta2=args.delta2,
            c1=args.c1,
            d1_lo=args.d1_lo,
            d1_hi=args.d1_hi,
            r2_pct=args.r2_pct,
            d1_preset=args.d1_preset,  # type: ignore[arg-type]
        )
        print(json.dumps(ev.__dict__, indent=2))
        return 0

    data = run_corpus_backtest(
        min_n=args.min_n,
        tier=args.tier,
        d1_preset=args.d1_preset,  # type: ignore[arg-type]
        r2_pct=args.r2_pct,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2))
    args.markdown.write_text(format_report(data))
    print(f"Wrote {args.output}")
    print(f"Wrote {args.markdown}")
    for mid, s in data["summary"].items():
        if s["applicability"]["applicable"]:
            print(f"  {mid}: {s.get('success_pct', 'n/a')}% success ({s['success_count']}/{s['applicable_count']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
