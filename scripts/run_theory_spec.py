#!/usr/bin/env python3
"""
Run the unified theory specification harness.

Orchestrates structural validation, UniMath corpora, revelation discovery,
creative theories, optional C-Theory backtests, and aggregates one report.

    python3 scripts/run_theory_spec.py
    python3 scripts/run_theory_spec.py --phase fast
    python3 scripts/run_theory_spec.py --phase full
    python3 scripts/run_theory_spec.py --aggregate-only

Governed runbook::

    python3 -m agentflow runbook examples/theory_spec_runbook.json --goal "full theory"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.theory_spec.aggregate import aggregate_report
from kangaroo_solver.theory_spec.phases import FAST_PHASES, FULL_PHASES, run_phases
from kangaroo_solver.theory_spec.report import render_markdown

PHASE_SETS = {
    "fast": FAST_PHASES,
    "full": FULL_PHASES,
    "aggregate": ("aggregate",),
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--phase",
        choices=("fast", "full", "aggregate"),
        default="fast",
        help="fast=math+unimath+revelation+creative+aggregate; full adds structural+hunt_sim",
    )
    ap.add_argument("--puzzle", type=int, default=135)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("output/theory_spec_report.json"),
    )
    ap.add_argument(
        "--aggregate-only",
        action="store_true",
        help="Merge existing output/*.json artifacts without re-running probes",
    )
    args = ap.parse_args()

    write = not args.no_write
    out_dir = args.out.parent

    if args.aggregate_only or args.phase == "aggregate":
        report = aggregate_report(root=_ROOT, puzzle=args.puzzle)
        if write:
            args.out.write_text(json.dumps(report, indent=2) + "\n")
            md_path = args.out.with_suffix(".md")
            md_path.write_text(render_markdown(report) + "\n")
            print(f"wrote {args.out} and {md_path}", flush=True)
        print(json.dumps({"all_hard_gates_ok": report["all_hard_gates_ok"], "hard_gates": report["hard_gates"]}, indent=2))
        return 0 if report["all_hard_gates_ok"] else 1

    phases = PHASE_SETS[args.phase]
    results, code = run_phases(phases, write=write, puzzle=args.puzzle)
    if write and "aggregate" in results:
        agg_path = Path(results["aggregate"].artifacts.get("json", args.out))
        if agg_path.is_file():
            args.out = agg_path

    summary = {k: {"ok": v.ok, "detail": v.detail, "elapsed_s": v.elapsed_s} for k, v in results.items()}
    print(json.dumps(summary, indent=2), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
