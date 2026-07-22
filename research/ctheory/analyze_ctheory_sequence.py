#!/usr/bin/env python3
"""
C-Theory outcome table for puzzle sequence N=75,80,...,130 (+ #135 hints).

Shows decomposition, S3 level-3, tier coverage, and extrapolation patterns.
"""

from __future__ import annotations

import argparse
import math

from kangaroo_solver.ctheory import (
    TRAILING_138,
    decompose_full,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    decompose_level4,
    estimate_delta2,
    fused_r2,
    r2_search_window,
    s3_deterministic,
    s4_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import research_r2_anchors, trailing_decomp


def tier_hit(n: int, r2: int, pct: float) -> bool:
    if pct <= 0:
        return r2 in {r for _, r, _ in research_r2_anchors(n, pct, anchors_only=True)}
    _, lo, hi = r2_search_window(n, pct)
    return lo <= r2 <= hi


def analyze(levels: list[int], include_135: bool = True) -> str:
    lines = [
        "# C-Theory sequence analysis\n",
        "| N | R2 | FUSED | err% | S4 | S3 | γ3 | δ3 | γ4 | δ4 | C1 | C2 | Δ2 | ±3% |",
        "|---|-----|-------|------|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|",
    ]
    solved = []
    for n in levels:
        if n == 135 and include_135:
            d = decompose_full(TRAILING_138)
            fused = fused_r2(n)
            err = (d.r2 - fused) / fused * 100
            lines.append(
                f"| 135* | {d.r2:,} | {fused:.0f} | {err:+.1f}% | {d.s4} | {d.s3} | {d.g3} | {d.delta3:,} | "
                f"{d.g4} | {d.delta4} | ? | {d.c2} | {d.delta2:,} | "
                f"{'✓' if tier_hit(n,d.r2,0.03) else '✗'} |"
            )
            continue
        p = get_puzzle(n)
        if not p or not p.private_key:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        fused = fused_r2(n)
        err = (d.r2 - fused) / fused * 100
        solved.append((n, d.r2))
        lines.append(
            f"| {n} | {d.r2:,} | {fused:.0f} | {err:+.1f}% | {d.s4} | {d.s3} | {d.g3} | {d.delta3:,} | "
            f"{d.g4} | {d.delta4} | {d.c1} | {d.c2} | {d.delta2:,} | "
            f"{'✓' if tier_hit(n,d.r2,0.03) else '✗'} |"
        )

    if len(solved) >= 2:
        lines.append("\n## R2 gap-5 extrapolation\n")
        r125 = next((r for n, r in solved if n == 125), None)
        r130 = next((r for n, r in solved if n == 130), None)
        if r125 and r130:
            pred = int(r130 * r130 / r125)
            lines.append(f"- #125→#130 ratio extrapolation to #135: **R2 ≈ {pred:,}**")
            lines.append(f"- FUSED #135: **{fused_r2(135):.0f}**")
            tr2, _, _ = trailing_decomp()
            lines.append(f"- TRAILING hint: **{tr2:,}**")

        lines.append("\n## γ3 bands at S3=31 (#135)\n")
        s3 = s3_deterministic(135)
        for g3 in (1, 2, 3):
            lo = s3**3 + g3 * s3 * s3
            hi = lo + s3 * s3 - 1
            lines.append(f"- γ3={g3}: R2 ∈ [{lo:,}, {hi:,}]")

    lines.append("\n*135* row uses TRAILING_138 (in-range metadata, not verified k135).\n")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=str, default="")
    ap.add_argument("--levels", default="75,80,85,90,95,100,105,110,115,120,125,130,135")
    args = ap.parse_args()
    levels = [int(x) for x in args.levels.split(",")]
    report = analyze(levels)
    print(report)
    if args.o:
        from pathlib import Path
        Path(args.o).write_text(report)
        print(f"Wrote {args.o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
