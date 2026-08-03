#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     KANGAROO/CTHEORY/ANALYZE_CTHEORY_PUZZLE131
# SYSTEM:      KANGAROO — registry subsystem CTHEORY
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:50Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
C-Theory feasibility for Bitcoin puzzle #131 (address-only, no on-chain pubkey).

Cannot use Pollard kangaroo on Q — same constraint as #71. Σ(N) planners apply
for R₂ ordering; Phase 3 requires HASH160 address checks (~2^86 per top slot).

  python3 analyze_ctheory_puzzle131.py
  python3 analyze_ctheory_puzzle131.py --json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.ctheory import (
    C1_VALUES,
    C2_VALUES,
    decompose_full,
    estimate_costs,
    fused_r2,
    puzzle_bounded_d1,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
    s3_deterministic,
    TRAILING_138,
)
from kangaroo_solver.d1_narrowing import narrowed_d1_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import (
    enumerate_feasible_r2_lattice,
    sequence_g3_bands,
    sequence_g4_bands,
    two_phase_narrow_r2,
)


def gap5_extrap(n: int) -> int | None:
    """R₂ ≈ R₂(n-5) × R₂(n-5)/R₂(n-10) when those puzzles are solved."""
    p5 = get_puzzle(n - 5)
    p10 = get_puzzle(n - 10)
    if p5 and p10 and p5.private_key and p10.private_key:
        r5 = decompose_full(int(p5.private_key, 16)).r2
        r10 = decompose_full(int(p10.private_key, 16)).r2
        if r10:
            return int(r5 * r5 / r10)
    # Fallback: last two solved below n (e.g. #131 → #125, #130)
    solved = sorted(
        (p for p in load_puzzles() if p.private_key and p.number < n),
        key=lambda p: p.number,
    )
    if len(solved) < 2:
        return None
    p_a, p_b = solved[-2], solved[-1]
    r_a = decompose_full(int(p_a.private_key, 16)).r2
    r_b = decompose_full(int(p_b.private_key, 16)).r2
    if r_a == 0:
        return None
    return int(r_b * r_b / r_a)


def top_slot_cost(n: int) -> dict:
    p = get_puzzle(n)
    if not p:
        raise ValueError(f"no puzzle #{n}")
    lo, hi = p.range_min, p.range_max
    r2 = round(fused_r2(n))
    best: dict | None = None
    for c2 in C2_VALUES:
        for c1 in C1_VALUES:
            r1 = r2**3 + c2 * r2**2
            d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
            if d1_lo > d1_hi:
                continue
            width = d1_hi - d1_lo + 1
            row = {
                "r2": r2,
                "c2": c2,
                "c1": c1,
                "delta2": 0,
                "r1": r1,
                "d1_lo": d1_lo,
                "d1_hi": d1_hi,
                "d1_width": width,
                "d1_width_bits": width.bit_length() - 1 if width else 0,
            }
            if best is None or width < best["d1_width"]:
                best = row
    if best is None:
        return {"error": "no feasible top slot"}
    r1 = best["r1"]
    c1 = best["c1"]
    iv = narrowed_d1_interval(r1, c1, lo, hi, "high_n_minmax")
    best["high_n_d1_width"] = iv.width
    best["high_n_d1_reduction_pct"] = round(100 * (1 - iv.width / (r1 * r1)), 1)
    return best


def build_report() -> dict:
    p = get_puzzle(131)
    if not p:
        raise SystemExit("puzzle #131 not in database")

    lo, hi = p.range_min, p.range_max
    costs = estimate_costs(131)
    fused, r2_lo, r2_hi = r2_search_window(131, 0.01)
    slot = top_slot_cost(131)

    neighbors = []
    for nn in (125, 130):
        pn = get_puzzle(nn)
        if pn and pn.private_key:
            d = decompose_full(int(pn.private_key, 16))
            neighbors.append({
                "n": nn,
                "r2": d.r2,
                "g3": d.g3,
                "c1": d.c1,
                "c2": d.c2,
                "fused_err_pct": round(100 * (fused_r2(nn) - d.r2) / d.r2, 2),
            })

    return {
        "puzzle": 131,
        "address": p.address,
        "hash160": p.hash160,
        "has_pubkey": p.has_pubkey,
        "range_lo_hex": hex(lo),
        "range_hi_hex": hex(hi),
        "range_width_bits": (hi - lo + 1).bit_length() - 1,
        "trailing_in_range": lo <= TRAILING_138 <= hi,
        "blockers": {
            "no_pubkey": not p.has_pubkey,
            "pollard_kangaroo": "blocked without Q",
            "trailing_metadata": "not in #131 range",
            "full_address_brute": "~2^130 EC+HASH160",
        },
        "sigma_n": {
            "s3": s3_deterministic(131),
            "fused_r2": round(fused_r2(131), 2),
            "r2_linreg": round(r2_linreg(131), 2),
            "r2_pn_weighted": round(r2_pn_weighted(131), 2),
            "gap5_extrap": gap5_extrap(131),
            "g3_bands": list(sequence_g3_bands(131)),
            "g4_bands": list(sequence_g4_bands(131)),
            "fused_window_1pct": [r2_lo, r2_hi],
            "lattice_count": len(enumerate_feasible_r2_lattice(131)),
            "two_phase_r2_count": len(two_phase_narrow_r2(131)),
        },
        "neighbors": neighbors,
        "top_fused_slot": slot,
        "costs": {
            "classical_kangaroo_ops": costs.classical_kangaroo_ops,
            "phase3_wrapped_ops": costs.phase3_kangaroo_ops,
            "phase3_address_checks": costs.phase3_address_checks,
            "note": costs.note,
        },
        "verdict": {
            "can_solve_with_current_data": False,
            "tier": "II planner only until pubkey appears or k found",
            "honest_path": "address-only C-Theory scan like #71; ~2^86+ checks per slot",
            "sigma_validation": "needs actual k131 — not in corpus",
        },
    }


def render_md(data: dict) -> str:
    s = data["sigma_n"]
    b = data["blockers"]
    v = data["verdict"]
    slot = data["top_fused_slot"]

    lines = [
        "# C-Theory — Puzzle #131 feasibility",
        "",
        "## Hard blockers",
        "",
        f"- **Address:** `{data['address']}`",
        f"- **On-chain pubkey:** {'yes' if data['has_pubkey'] else '**none**'}",
        f"- **Pollard kangaroo:** {b['pollard_kangaroo']}",
        f"- **TRAILING_138 in range:** {data['trailing_in_range']} (no DP metadata cut at this tier)",
        f"- **Full-range address brute:** {b['full_address_brute']}",
        "",
        "## Σ(N) predictions (train on #75–#130)",
        "",
        f"| Model | R₂ @ #131 |",
        f"|-------|----------:|",
        f"| FUSED | **{s['fused_r2']}** |",
        f"| linreg | {s['r2_linreg']} |",
        f"| pn_weighted | {s['r2_pn_weighted']} |",
        f"| gap-5 extrap | {s['gap5_extrap']} |",
        "",
        f"- S₃ = **{s['s3']}** · γ₃ bands **{s['g3_bands']}** · γ₄ **{s['g4_bands']}**",
        f"- Feasible R₂ lattice: **{s['lattice_count']}** · two_phase narrow: **{s['two_phase_r2_count']}**",
        f"- FUSED ±1% window: **{s['fused_window_1pct'][0]}–{s['fused_window_1pct'][1]}**",
        "",
        "## Neighbors (solved)",
        "",
    ]
    for nb in data["neighbors"]:
        lines.append(
            f"- #{nb['n']}: R₂={nb['r2']} γ₃={nb['g3']} C₁={nb['c1']} C₂={nb['c2']} "
            f"(FUSED err {nb['fused_err_pct']}%)"
        )

    lines += [
        "",
        "## Top FUSED slot (Δ₂=0, address-check Phase 3)",
        "",
    ]
    if "error" in slot:
        lines.append(f"- {slot['error']}")
    else:
        lines += [
            f"- R₂={slot['r2']} C₂={slot['c2']} C₁={slot['c1']} R₁≈{slot['r1']}",
            f"- Puzzle-bounded D₁ width: **~2^{slot['d1_width_bits']}** ({slot['d1_width']:,} checks)",
            f"- high_n_minmax D₁ band: **~2^{iv_bits(slot)}** ({slot.get('high_n_d1_reduction_pct')}% narrower than full R₁²)",
        ]

    lines += [
        "",
        "## Verdict",
        "",
        f"- **Can we solve #131 with our data now?** **{v['can_solve_with_current_data']}**",
        f"- {v['honest_path']}",
        f"- Σ(N) generation law: **{v['sigma_validation']}**",
        "",
        "## What would unlock a hunt",
        "",
        "1. **Pubkey on-chain** (someone spends #131) → GPU D₁ kangaroo like #135",
        "2. **Or** address-only farm: FUSED R₂ slots × HASH160 pipeline (`hunt_puzzle71.py` pattern)",
        "3. **When solved:** re-run `analyze_cli_clustering.py` to test γ₃+C₁ family vs #125/#130",
    ]
    return "\n".join(lines) + "\n"


def iv_bits(slot: dict) -> int:
    w = slot.get("high_n_d1_width", 0)
    return w.bit_length() - 1 if w else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_puzzle131.md"))
    ap.add_argument("--json", type=Path, default=Path("output/ctheory_puzzle131.json"))
    args = ap.parse_args()

    data = build_report()
    report = render_md(data)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(data, indent=2))
    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
