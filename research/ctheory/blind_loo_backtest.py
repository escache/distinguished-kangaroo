#!/usr/bin/env python3
"""
Blind leave-one-out backtest of the C-Theory #140-style pipeline.

Fixes the calibration-leak found 2026-09-19: `strategic_delta2_hints()` called
without ``exclude_n`` includes the key's own Δ2/R2² ratio among the ratio
centers, so the true Δ2 always appears in the hint list for N≥105 (the
"100% top-16" oracle result was self-confirmation). This backtest excludes
the target key from every calibration set and reports honest per-tier hit
rates, including the Δ2 exact-value requirement that dominates the plan.

Per key N (leaving N out of all calibration):
  - R2 tier   : is the true R2 in the tier's research jobs / FUSED top-K?
  - C2 tier   : is the true C2 in the search order?
  - Δ2 tier   : is the true Δ2 in the BLIND strategic hints (top-16)?
  - C1 tier   : is the true C1 in the search order?
  - D1 info   : distance from the true D1/R1² ratio to the nearest blind
                predicted center (linreg, gap5, other high-N ratios).

Usage:
  PYTHONPATH=. python3 research/ctheory/blind_loo_backtest.py
  PYTHONPATH=. python3 research/ctheory/blind_loo_backtest.py --min-n 105
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory import decompose_level1, decompose_level2  # noqa: E402
from kangaroo_solver.puzzle_db import load_puzzles  # noqa: E402
from kangaroo_solver.research import (  # noqa: E402
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    c2_search_order,
    d1_linreg_ratio,
    high_n_d1_ratios,
    rank_feasible_r2_by_fused,
    sequence_d1_gap5_predict,
    sequence_delta2_gap5_predict,
    strategic_delta2_hints,
)
from kangaroo_solver.wrapped_export import tier_r2_pct  # noqa: E402

OUT_JSON = ROOT / "output" / "blind_loo_backtest_20260919.json"
OUT_MD = ROOT / "output" / "blind_loo_backtest_20260919.md"


def simulate(n: int, k: int, *, tier: str = "focus", min_n: int = 105) -> dict:
    p = next(t for t in load_puzzles() if t.number == n)
    r1, c1, d1 = decompose_level1(k)
    r2, c2, d2 = decompose_level2(r1)
    lo, hi = p.range_min, p.range_max
    pct = tier_r2_pct(tier, n)

    # R2 tier: blind jobs (calibration uses keys < n by construction in
    # fused_r2 / gap predictors; LOO-clean).
    jobs = build_research_jobs(n, pct)
    r2_job_hit = any(j[1] == r2 and j[2] == c2 for j in jobs)
    ranked = rank_feasible_r2_by_fused(n)
    r2_rank = next((i + 1 for i, row in enumerate(ranked) if row["r2"] == r2), None)

    # Δ2 tier: BLIND hints — target key excluded from ratio calibration.
    hints_blind = strategic_delta2_hints(r2, c2, lo, hi, n, exclude_n=n)
    hints_leaky = strategic_delta2_hints(r2, c2, lo, hi, n)  # for leak audit
    rank_blind = next((i for i, d in enumerate(hints_blind) if d == d2), None)
    rank_leaky = next((i for i, d in enumerate(hints_leaky) if d == d2), None)

    c2_order = c2_search_order(n)
    c1_order = c1_search_order(n)
    c2_hit = c2 in c2_order
    c1_hit = c1 in c1_order

    # D1: nearest blind predicted ratio center to the true ratio.
    centers: list[tuple[float, str]] = []
    lr = d1_linreg_ratio(n, exclude_n=n)
    if lr is not None:
        centers.append((lr, "linreg"))
    centers += [(float(r), f"ratio_N{m}") for m, r in high_n_d1_ratios(exclude_n=n)]
    g5 = sequence_d1_gap5_predict(n, r1)
    if g5 is not None:
        centers.append((g5 / (r1 * r1), "gap5"))
    true_ratio = d1 / (r1 * r1)
    if centers:
        nearest = min(centers, key=lambda cr: abs(cr[0] - true_ratio))
        d1_dist = abs(nearest[0] - true_ratio)
        d1_source = nearest[1]
    else:
        d1_dist = None
        d1_source = None

    return {
        "n": n,
        "tier": tier,
        "r2": r2,
        "r2_job_hit": r2_job_hit,
        "r2_fused_rank": r2_rank,
        "c2": c2,
        "c2_hit": c2_hit,
        "delta2_rank_blind": rank_blind,
        "delta2_rank_leaky": rank_leaky,
        "delta2_in_blind_top16": rank_blind is not None and rank_blind < DEFAULT_DELTA2_HINTS_MAX,
        "c1": c1,
        "c1_hit": c1_hit,
        "true_d1_ratio": round(true_ratio, 6),
        "d1_nearest_center": d1_source,
        "d1_center_distance": round(d1_dist, 6) if d1_dist is not None else None,
        "blind_full_slot": r2_job_hit and c2_hit and (rank_blind is not None and rank_blind < DEFAULT_DELTA2_HINTS_MAX) and c1_hit,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=105)
    ap.add_argument("--tier", default="focus")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    puzzles = load_puzzles()
    rows = []
    for p in sorted(puzzles, key=lambda x: x.number):
        if not p.solved or p.number < args.min_n:
            continue
        rows.append(simulate(p.number, int(p.private_key, 16), tier=args.tier))

    n = len(rows)
    summary = {
        "keys": n,
        "min_n": args.min_n,
        "tier": args.tier,
        "r2_job_hit": sum(1 for r in rows if r["r2_job_hit"]),
        "c2_hit": sum(1 for r in rows if r["c2_hit"]),
        "delta2_blind_top16": sum(1 for r in rows if r["delta2_in_blind_top16"]),
        "delta2_blind_any": sum(1 for r in rows if r["delta2_rank_blind"] is not None),
        "delta2_leaky_top16": sum(1 for r in rows if r["delta2_rank_leaky"] is not None and r["delta2_rank_leaky"] < DEFAULT_DELTA2_HINTS_MAX),
        "c1_hit": sum(1 for r in rows if r["c1_hit"]),
        "blind_full_slot": sum(1 for r in rows if r["blind_full_slot"]),
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    if not args.no_write:
        OUT_JSON.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))

    lines = [
        "# Blind LOO backtest of the C-Theory pipeline (2026-09-19)",
        "",
        "Every calibration set excludes the target key (leave-one-out).",
        "The Δ2 tier requires an **exact** value match: one wrong Δ2 gives a",
        "wrong R1 and the D1 kangaroo on that slot finds nothing.",
        "",
        f"| Metric | Keys ≥ {args.min_n} ({n}) |",
        "|--------|------|",
        f"| R2 in tier jobs | {summary['r2_job_hit']}/{n} |",
        f"| C2 in search order | {summary['c2_hit']}/{n} |",
        f"| Δ2 in BLIND top-{DEFAULT_DELTA2_HINTS_MAX} hints | {summary['delta2_blind_top16']}/{n} |",
        f"| Δ2 anywhere in blind hints | {summary['delta2_blind_any']}/{n} |",
        f"| Δ2 in LEAKY top-{DEFAULT_DELTA2_HINTS_MAX} (old harness) | {summary['delta2_leaky_top16']}/{n} |",
        f"| C1 in search order | {summary['c1_hit']}/{n} |",
        f"| Blind full slot (R2∧C2∧Δ2∧C1) | {summary['blind_full_slot']}/{n} |",
        "",
        "## Per-key",
        "",
        "| N | R2 rank | C2 | Δ2 blind rank | Δ2 leaky rank | C1 | D1 ratio | D1 center dist |",
        "|---|---------|----|---------------|---------------|----|----------|----------------|",
    ]
    for r in rows:
        lines.append(
            f"| {r['n']} | {r['r2_fused_rank']} | {r['c2']} | {r['delta2_rank_blind']} "
            f"| {r['delta2_rank_leaky']} | {r['c1']} | {r['true_d1_ratio']} "
            f"| {r['d1_center_distance']} ({r['d1_nearest_center']}) |"
        )
    if not args.no_write:
        OUT_MD.write_text("\n".join(lines) + "\n")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
