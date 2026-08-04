#!/usr/bin/env python3
"""Analyze N/9 residual (ε = N/9 - log₂ R2) and its correlations.

Run with PYTHONPATH=. .venv/bin/python research/r2_residual_analysis.py
"""

from __future__ import annotations

import math
import statistics
import collections

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.phase2 import feasible_r1_interval
from kangaroo_solver.puzzle_db import load_puzzles


def main() -> int:
    rows: list[dict[str, float | int | None]] = []
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = int(p.private_key, 16)
        r1, c1, d1 = decompose_level1(d)
        r2, c2, d2 = decompose_level2(r1)
        if r2 <= 0:
            continue
        eps = (p.number) / 9 - math.log2(r2)
        res1 = (p.number) / 3 - math.log2(r1)
        rfrac: float | None = None
        bounds = feasible_r1_interval(p.range_min, p.range_max)
        if bounds:
            rlo, rhi = bounds
            if rhi > rlo:
                rfrac = (r1 - rlo) / (rhi - rlo)
        rows.append(
            {
                "n": p.number,
                "mod9": p.number % 9,
                "c1": c1,
                "d1_frac": d1 / (r1 * r1),
                "res1": res1,
                "c2": c2,
                "d2_frac": d2 / (r2 * r2),
                "eps": eps,
                "rfrac": rfrac,
            }
        )

    subset = [r for r in rows if r["n"] >= 60]
    print(f"Analysis based on {len(subset)} solved puzzles with N >= 60\n")

    print("Mean ε = N/9 - log₂(R2) by N mod 9:")
    g = collections.defaultdict(list)
    for r in subset:
        g[int(r["mod9"])].append(float(r["eps"]))
    for m in sorted(g):
        vals = g[m]
        print(
            f"  mod9={m}: n={len(vals)}  mean={statistics.mean(vals):.4f}  "
            f"std={statistics.stdev(vals):.4f}"
        )

    print("\nMean ε by C2:")
    g = collections.defaultdict(list)
    for r in subset:
        g[int(r["c2"])].append(float(r["eps"]))
    for c in sorted(g):
        vals = g[c]
        print(
            f"  C2={c}: n={len(vals)}  mean={statistics.mean(vals):.4f}  "
            f"std={statistics.stdev(vals):.4f}"
        )

    print("\nPearson correlations with ε (excluding tautological res1/rfrac):")
    keys = ["n", "mod9", "c1", "d1_frac", "c2", "d2_frac"]
    for k in keys:
        vals = [float(r[k]) for r in subset if r[k] is not None]
        eps = [float(r["eps"]) for r in subset if r[k] is not None]
        if len(vals) < 2:
            continue
        corr = statistics.correlation(vals, eps)
        print(f"  {k}: {corr:+.3f}")

    print("\nNote: ε = res1 / 3, and rfrac is the R1 fractional position in its feasible interval; both are tautological correlates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
