#!/usr/bin/env python3
"""
Compare C-Theory CSP variable orderings on solved puzzle keys.

Measures hit rate (true slot found), slot fanout, and backtrack/prune counts
for fixed vs MRV vs degree strategies without touching the GPU export path.

Usage:
  python3 research/ctheory/backtest_csp_orderings.py
  python3 research/ctheory/backtest_csp_orderings.py --graph 135
  python3 research/ctheory/backtest_csp_orderings.py --strategy fixed mrv --min-n 105
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory_csp import (  # noqa: E402
    build_constraint_graph,
    compare_orderings,
)

OUT_JSON = ROOT / "output" / "csp_ordering_backtest.json"
OUT_GRAPH = ROOT / "output" / "ctheory_constraint_graph.json"


def format_report(data: dict) -> str:
    lines = [
        "# C-Theory CSP ordering backtest",
        "",
        f"Keys: N≥{data['min_n']}, R₂ window pct={data['r2_pct']}, "
        f"D₁ preset={data['d1_preset']}.",
        "",
        "| Strategy | Puzzles | Hit % | Mean slots | Mean backtracks | Pruned R₂ | Pruned Δ₂ |",
        "|----------|---------|-------|------------|-----------------|-----------|-----------|",
    ]
    for strategy, s in data["summary"].items():
        lines.append(
            f"| {strategy} | {s['puzzles']} | {s['hit_pct']}% | {s['mean_slots']} | "
            f"{s['mean_backtracks']} | {s['mean_pruned_r2']} | {s['mean_pruned_delta2']} |"
        )
    lines.extend([
        "",
        "Hit % = blind search yields the true (R₂,C₂,Δ₂,C₁) slot before exhaustion.",
        "Strategies share the same propagators; only variable order differs.",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="C-Theory CSP ordering backtest")
    ap.add_argument("--min-n", type=int, default=105)
    ap.add_argument("--r2-pct", type=float, default=0.01)
    ap.add_argument(
        "--d1-preset",
        choices=["full", "high_n_minmax", "two_phase_high_n", "puzzle_bounded"],
        default="full",
    )
    ap.add_argument(
        "--strategy",
        nargs="*",
        default=["fixed", "mrv", "degree"],
        choices=["fixed", "mrv", "degree", "custom"],
    )
    ap.add_argument("--graph", type=int, metavar="N", help="emit constraint graph JSON for puzzle N")
    ap.add_argument("--g3-band", action="store_true", help="add γ₃ band constraint to graph metadata")
    ap.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    ap.add_argument("--markdown", type=Path, default=ROOT / "output" / "csp_ordering_backtest.md")
    args = ap.parse_args()

    if args.graph is not None:
        extra = ["g3_band"] if args.g3_band else None
        graph = build_constraint_graph(args.graph, r2_pct=args.r2_pct, constraints=extra)
        OUT_GRAPH.parent.mkdir(parents=True, exist_ok=True)
        OUT_GRAPH.write_text(json.dumps(graph, indent=2))
        print(f"Wrote {OUT_GRAPH} ({len(graph['nodes'])} nodes, {len(graph['edges'])} edges)")
        return 0

    data = compare_orderings(
        min_n=args.min_n,
        strategies=tuple(args.strategy),  # type: ignore[arg-type]
        r2_pct=args.r2_pct,
        d1_preset=args.d1_preset,  # type: ignore[arg-type]
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2))
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(format_report(data))
    print(format_report(data))
    print(f"\nWrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
