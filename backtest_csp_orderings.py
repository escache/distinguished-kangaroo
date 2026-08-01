#!/usr/bin/env python3
"""Backtest CSP variable orderings and export prune-rate analysis."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.csp import backtest_variable_orderings, build_ctheory_csp_graph

OUT_JSON = Path("output/csp_ordering_backtest.json")
OUT_MD = Path("output/csp_ordering_backtest.md")
OUT_GRAPH = Path("output/csp_hunt_graph.json")


def render_md(report: dict) -> str:
    lines = [
        "# CSP hunt — variable ordering backtest",
        "",
        f"Keys tested: N≥{report['min_n']} (pubkey puzzles with private keys)",
        f"Narrowing preset: `{report['narrowing']}`",
        f"Δ₂ hint cap: {report['max_delta2']}",
        "",
        "## Ordering summary",
        "",
        "| Ordering | Found | Δ₂ hint hit | Prune rate @ #135 | Slots emitted @ #135 |",
        "|----------|------:|------------:|-------------------:|---------------------:|",
    ]
    for name, row in report["ordering_summary"].items():
        total = row["total"] or 1
        lines.append(
            f"| `{name}` | {row['found']}/{total} | "
            f"{row['hint_capped']}/{total} | "
            f"{row.get('prune_rate_135', '—')} | "
            f"{row.get('assignments_emitted_135', '—')} |"
        )
    lines += [
        "",
        "## Architecture",
        "",
    ]
    arch = report["graph"]["architecture"]
    for layer in arch.get("layers", []):
        lines.append(f"- {layer}")
    lines += [
        "",
        f"_{arch.get('migration_note', '')}_",
        "",
        "## Per-ordering prune breakdown @ #135",
        "",
    ]
    for name, row in report["ordering_summary"].items():
        by_c = row.get("prune_by_constraint_135") or {}
        if not by_c:
            continue
        lines.append(f"### `{name}`")
        lines.append("")
        for cname, count in sorted(by_c.items(), key=lambda x: -x[1]):
            lines.append(f"- `{cname}`: {count:,} branches pruned")
        lines.append("")

    lines += [
        "## Constraint graph",
        "",
        f"Variables: {len(report['graph']['variables'])} · "
        f"Constraints: {len(report['graph']['constraints'])}",
        "",
        "Full graph: `output/csp_hunt_graph.json`",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="CSP variable-ordering backtest")
    ap.add_argument("--min-n", type=int, default=75)
    ap.add_argument("--narrowing", default="two_phase")
    ap.add_argument("--max-delta2", type=int, default=16)
    ap.add_argument("--graph-only", action="store_true", help="export CSP graph only")
    args = ap.parse_args()

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

    graph = build_ctheory_csp_graph(135)
    OUT_GRAPH.write_text(json.dumps(graph.as_dict(), indent=2))
    print(f"Wrote {OUT_GRAPH}")

    if args.graph_only:
        return 0

    report = backtest_variable_orderings(
        min_n=args.min_n,
        narrowing=args.narrowing,
        max_delta2=args.max_delta2,
    )
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")

    best = max(
        report["ordering_summary"].items(),
        key=lambda x: (x[1]["found"], -(x[1].get("prune_rate_135") or 0)),
    )
    print(f"Best ordering by recall: {best[0]} ({best[1]['found']}/{best[1]['total']} found)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
