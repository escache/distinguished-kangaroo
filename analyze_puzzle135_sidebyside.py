#!/usr/bin/env python3
"""Side-by-side C-Theory vs GLV decomposition for puzzle #135 candidates."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from kangaroo_solver.ctheory import (
    C1_VALUES,
    C2_VALUES,
    TRAILING_138,
    decompose_full,
    decompose_level1,
    decompose_level2,
    estimate_costs,
    fused_r2,
    kangaroo_ops,
    phase3_q_from_r1,
    puzzle_bounded_d1,
    reconstruct_k,
    r2_search_window,
    wrapped_ct_window,
)
from kangaroo_solver.ec_decompose import LAMBDA, compare_ctheory_vs_glv, glv_decompose
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import trailing_decomp


def candidate_chain(r2: int, c2: int, delta2: int, c1: int, *, label: str) -> dict:
    r1 = r2**3 + c2 * r2**2 + delta2
    base = r1**3 + c1 * r1 * r1
    k_lo, k_hi = 2**134, 2**135 - 1
    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
    ww = wrapped_ct_window(r1, c1, 627)
    p = get_puzzle(135)
    q_hex = phase3_q_from_r1(p.public_key, r1, c1) if p and p.public_key else None

    # GLV on a representative k (mid-D1) — not the true key, shows EC layer only
    k_mid = base + (d1_lo + d1_hi) // 2 if d1_hi >= d1_lo else base
    glv = glv_decompose(k_mid)
    ctheory_full = decompose_full(k_mid) if k_mid else None

    return {
        "label": label,
        "r2": r2,
        "c2": c2,
        "delta2": delta2,
        "r1": r1,
        "c1": c1,
        "d1_search_lo": d1_lo,
        "d1_search_hi": d1_hi,
        "d1_candidates": max(0, d1_hi - d1_lo + 1),
        "k_base": base,
        "k_mid_bits": k_mid.bit_length(),
        "wrapped_span": ww.span,
        "phase3_kangaroo_ops": kangaroo_ops(math.log2(max(ww.span, 2))),
        "q_hex_prefix": q_hex[:20] + "…" if q_hex else None,
        "ctheory_mid": {
            "r1": ctheory_full.r1 if ctheory_full else r1,
            "c1": ctheory_full.c1 if ctheory_full else c1,
            "r2": ctheory_full.r2 if ctheory_full else r2,
            "delta2": ctheory_full.delta2 if ctheory_full else delta2,
        },
        "glv_on_k_mid": {
            "r1_bits": glv.r1_bits,
            "r2_bits": glv.r2_bits,
            "lambda": hex(LAMBDA),
        },
    }


def format_report(candidates: list[dict]) -> str:
    costs = estimate_costs(135)
    fused, r2_lo, r2_hi = r2_search_window(135)
    tr2, tc2, td2 = trailing_decomp()
    tr1, _, _ = decompose_level1(TRAILING_138)

    lines = [
        "# Puzzle #135 — C-Theory vs GLV side-by-side",
        "",
        "## Target",
        "",
        "- Range: `[2^134, 2^135)`",
        "- Pubkey-known → Phase 3 kangaroo on `Q = P − (R1³ + C1·R1²)·G`",
        "",
        "## Two decomposition layers (do not confuse names)",
        "",
        "| Layer | What it splits | #135 role |",
        "|-------|----------------|-----------|",
        "| **C-Theory** | Private key into cubic hierarchy | **Search** — find R2,C2,Δ2,C1,D1 |",
        "| **GLV** | Scalar mod n for EC mul | **Speed** — faster `d·G` inside kangaroo |",
        "",
        "## Phase 1 anchors",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| FUSED R2 | {fused:,.1f} |",
        f"| ±1% window | {r2_lo:,} – {r2_hi:,} |",
        f"| TRAILING R2 | {tr2:,} (C2={tc2}, Δ2={td2:,}) |",
        f"| TRAILING R1 (metadata) | {tr1:,} |",
        f"| Classical kangaroo | ~2^{135/2:.1f} ops |",
        f"| Wrapped phase 3 (est.) | ~2^{math.log2(costs.phase3_kangaroo_ops):.1f} ops |",
        "",
        "## Candidate chains",
        "",
    ]

    for c in candidates:
        lines.extend([
            f"### {c['label']}",
            "",
            "**C-Theory chain (search parameters):**",
            "",
            "```",
            f"R2 = {c['r2']:,}   C2 = {c['c2']}   Δ2 = {c['delta2']:,}",
            f"R1 = R2³ + C2·R2² + Δ2 = {c['r1']:,}  ({c['r1'].bit_length()} bits)",
            f"C1 = {c['c1']}",
            f"k  = R1³ + C1·R1² + D1",
            f"     base (D1=0) = {c['k_base']:,}  ({c['k_base'].bit_length()} bits)",
            f"D1 ∈ [{c['d1_search_lo']:,}, {c['d1_search_hi']:,}]  ({c['d1_candidates']:,} values, ~2^{math.log2(max(c['d1_candidates'],2)):.1f})",
            "```",
            "",
            f"- Wrapped CT span ≈ {c['wrapped_span']:,} → kangaroo ~2^{math.log2(c['phase3_kangaroo_ops']):.1f} ops/slot",
            f"- Q target prefix: `{c['q_hex_prefix']}`",
            "",
            "**GLV on representative k (mid-D1) — EC speed layer only:**",
            "",
            f"- k_mid ≈ 2^{c['k_mid_bits']} bits",
            f"- GLV halves: r1 ≈ {c['glv_on_k_mid']['r1_bits']}b, r2 ≈ {c['glv_on_k_mid']['r2_bits']}b",
            f"- Does **not** tell you R2 or Δ2 — unrelated to C-Theory R1/R2",
            "",
        ])

    lines.extend([
        "## Verification (TRAILING metadata)",
        "",
        f"TRAILING_138 decomposes to R2={tr2:,}, not the puzzle key.",
        f"Reconstruct check: R1 = {tr2**3 + tc2*tr2**2 + td2:,} = {tr1:,}? {tr1 == tr2**3 + tc2*tr2**2 + td2}",
        "",
        "## Run",
        "",
        "```bash",
        "python3 analyze_puzzle135_sidebyside.py -o output/puzzle135_sidebyside.md",
        "python3 benchmark_cpu_ec.py   # GLV scalar_mul speedup (python backend)",
        "```",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", type=Path, default=Path("output/puzzle135_sidebyside.md"))
    args = ap.parse_args()

    tr2, tc2, td2 = trailing_decomp()
    fused_i = int(fused_r2(135))

    candidates = [
        candidate_chain(tr2, tc2, td2, c1=2, label="TRAILING (R2=32,003, C2=0, Δ2=55,703,163)"),
        candidate_chain(fused_i, 0, 0, c1=0, label=f"FUSED seed (R2={fused_i:,}, C2=0, Δ2=0)"),
        candidate_chain(fused_i, 2, 0, c1=2, label=f"FUSED + C2=2 (R2={fused_i:,}, C2=2, Δ2=0)"),
    ]

    report = format_report(candidates)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
