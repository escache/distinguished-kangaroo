#!/usr/bin/env python3
"""C-Theory predictions for unsolved high-N puzzles (k135-calibrated)."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from kangaroo_solver.ctheory import (
    d1_kangaroo_required_ops,
    decompose_full,
    decompose_level3,
    estimate_delta2,
    fused_r2,
    iter_r2_from_g3_band,
    r2_gap5,
    r2_gap15,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    d1_linreg_ratio,
    enumerate_feasible_r2_lattice,
    sequence_delta2_gap5_predict,
)


def puzzle_r2_window_pct(n: int) -> float:
    """Recommended R2 search half-width; wider at high N after #135 miss."""
    if n >= 140:
        return 0.05
    if n >= 130:
        return 0.03
    return 0.01


def predict_r2_center(n: int) -> dict[str, float]:
    """Blend models with #135 lesson: linreg/gap5 beat FUSED at high N."""
    fused = fused_r2(n)
    linreg = r2_linreg(n)
    g5 = r2_gap5(n)
    g15 = r2_gap15(n)
    pn = r2_pn_weighted(n)

    # Weights shift toward gap5/linreg when gap5 is available (N≥140).
    if g5 is not None:
        center = 0.25 * fused + 0.35 * linreg + 0.40 * g5
        primary = "gap5_k135"
    else:
        center = 0.35 * fused + 0.45 * linreg + 0.20 * pn
        primary = "linreg_blend"

    return {
        "center": center,
        "fused": fused,
        "linreg": linreg,
        "gap5": g5 or float("nan"),
        "gap15": g15 or float("nan"),
        "pn_weighted": pn,
        "primary": primary,
    }


def predict_gamma3(n: int) -> tuple[int, ...]:
    """γ3 candidates from recent solved sequence."""
    seq: list[int] = []
    k135 = 0x6D9392A16883F90903D5F78DA57AF07EB2
    for puzzle_n in (120, 125, 130, 135):
        if puzzle_n == 135:
            seq.append(decompose_full(k135).g3)
            continue
        p = get_puzzle(puzzle_n)
        if p and p.private_key:
            seq.append(decompose_full(int(p.private_key, 16)).g3)
    if not seq:
        return (2, 3)
    last = seq[-1]
    if len(seq) >= 2 and seq[-1] == seq[-2]:
        return (last, last + 1)
    return (last,)


def predict_delta2(n: int, r2: int, c2: int, k_lo: int, k_hi: int) -> dict[str, int | None]:
    d135 = decompose_full(0x6D9392A16883F90903D5F78DA57AF07EB2)
    ratio = d135.delta2 / (d135.r2 * d135.r2)
    ratio_scaled = int(ratio * r2 * r2)
    return {
        "ratio_from_135": ratio_scaled,
        "gap5": sequence_delta2_gap5_predict(n, r2, c2),
        "range_estimate": estimate_delta2(r2, c2, k_lo, k_hi),
    }


def format_report(n: int) -> str:
    p = get_puzzle(n)
    if not p or not p.public_key:
        return f"Puzzle #{n} not found or has no pubkey.\n"

    k_lo, k_hi = p.range_min, p.range_max
    preds = predict_r2_center(n)
    r2_center = int(round(preds["center"]))
    pct = puzzle_r2_window_pct(n)
    _, wlo, whi = r2_search_window(n, pct)
    s3 = s3_deterministic(n)
    g3_candidates = predict_gamma3(n)

    lines = [
        f"# C-Theory prediction — puzzle #{n} (k135-calibrated)\n",
        f"- **Pubkey:** `{p.public_key}`",
        f"- **Address:** `{p.address}`",
        f"- **Range:** `[{k_lo:#x}, {k_hi:#x}]`",
        "",
        "## R2 prediction",
        "",
        "| Model | R2 |",
        "|-------|-----|",
    ]
    for label in ("fused", "linreg", "gap5", "gap15", "pn_weighted"):
        val = preds[label]
        if val == val:  # not nan
            lines.append(f"| {label} | {val:,.1f} |")
    lines.extend([
        f"| **recommended center** | **{r2_center:,}** ({preds['primary']}) |",
        "",
        f"Search window: **±{pct*100:.0f}%** → R2 ∈ [{wlo:,}, {whi:,}] ({whi - wlo + 1:,} values)",
        "",
        "## Anchors",
        "",
        f"- S3 = {s3}, S4 = {s4_deterministic(n)}, S5 = {s5_deterministic(n)}",
        f"- γ3 candidates: {list(g3_candidates)}",
        "",
        "### Decomposed level-3 at key R2 values",
        "",
    ])
    for label, r2_val in (
        ("FUSED", int(round(preds["fused"]))),
        ("blend center", r2_center),
    ):
        s3_d, g3_d, d3_d = decompose_level3(r2_val)
        lines.append(
            f"- {label} R2={r2_val:,} → **S3={s3_d}, γ3={g3_d}, δ3={d3_d}** "
            f"(anchor S3={s3}{' — mismatch' if s3_d != s3 else ''})"
        )
    lines.extend([
        "",
        "### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)",
        "",
    ])
    for g3 in g3_candidates:
        band = list(iter_r2_from_g3_band(n, g3, s3))
        hit = band[0] <= r2_center <= band[-1]
        lines.append(
            f"- anchor γ3={g3}: [{band[0]:,}, {band[-1]:,}] "
            f"({'contains blend center' if hit else 'miss'})"
        )

    lattice = enumerate_feasible_r2_lattice(n)
    lines.extend([
        "",
        f"Feasible lattice: {len(lattice)} R2 values [{min(lattice):,}, {max(lattice):,}]",
        "",
        "## C1 / C2 (post-#135 correction)",
        "",
        "- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2",
        "- **C2:** `0` only for N≥130",
        "",
        "## Δ2 prediction at recommended R2",
        "",
    ])
    d2 = predict_delta2(n, r2_center, 0, k_lo, k_hi)
    for key, val in d2.items():
        lines.append(f"- {key}: `{val:,}`" if val is not None else f"- {key}: n/a")

    r1 = r2_center**3 + (d2["ratio_from_135"] or 0)
    ops = d1_kangaroo_required_ops(r1)
    d1_ratio = d1_linreg_ratio(n)
    lines.extend([
        "",
        "## Phase 3 (D1 kangaroo)",
        "",
        f"- Typical R1 ≈ `{r1:,}`",
        f"- Ops/slot ≈ `2^{math.log2(ops):.1f}`",
        f"- D1/R1² linreg center ≈ `{d1_ratio:.4f}`" if d1_ratio else "",
        "",
        "## #135 lessons applied",
        "",
        "1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.",
        "2. C1=2 bias from #130 was wrong; #135 had C1=0.",
        "3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.",
        "4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.",
        "5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=140)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_puzzle140.md"))
    args = ap.parse_args()
    report = format_report(args.puzzle)
    print(report)
    if args.o:
        args.o.parent.mkdir(parents=True, exist_ok=True)
        args.o.write_text(report)
        print(f"Wrote {args.o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
