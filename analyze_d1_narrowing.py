#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_D1_NARROWING
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 6 passed in 0.05s (tests/test_d1_narrowing.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:50Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Audit D1 search-window narrowing for puzzle #135 (Tier I).

Tests puzzle bounds, wrapped CT, remainder recursion, ratio bands, and LOO
coverage on solved keys. Recommends ``high_n_minmax`` / ``two_phase_high_n``
when ≥50% width reduction is required.

  python3 analyze_d1_narrowing.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import d1_kangaroo_budget, fused_r2
from kangaroo_solver.d1_narrowing import (
    HIGH_N_CALIBRATION,
    HIGH_N_D1_RATIO_MAX,
    HIGH_N_D1_RATIO_MIN,
    audit_falsified_methods,
    d1_kangaroo_ops_bits,
    interval_reduction_pct,
    narrowed_d1_interval,
    summarize_d1_narrowing_ladder,
    two_phase_d1_intervals,
)
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.wrapped_export import build_narrow_slots


def _example_r1(n: int = 135) -> tuple[int, int, int, int]:
    target = get_puzzle(n)
    slots = build_narrow_slots(n, preset="two_phase", max_slots=1, tight_c1=True)
    if slots:
        s = slots[0]
        return s["r1"], s["c1"], target.range_min, target.range_max
    r2 = round(fused_r2(n))
    r1 = r2**3
    return r1, 2, target.range_min, target.range_max


def render_md(
    ladder: list[dict],
    falsified: dict,
    *,
    r1: int,
    c1: int,
    k_lo: int,
    k_hi: int,
    slot_cost_full: dict,
    slot_cost_narrow: dict,
) -> str:
    full_ops = d1_kangaroo_ops_bits(0, r1 * r1 - 1)
    hn_iv = narrowed_d1_interval(r1, c1, k_lo, k_hi, "high_n_minmax")
    hn_red = interval_reduction_pct(r1, hn_iv.d1_lo, hn_iv.d1_hi)
    lines = [
        "# D1 search-window narrowing audit (#135)",
        "",
        "Goal: shrink per-slot D1 kangaroo width by **≥50%** with honest Tier I validation.",
        "",
        f"Example slot R₁ bits: **{r1.bit_length()}** (FUSED-nearest narrow export).",
        f"Full D1 width: **{r1.bit_length() * 2}** bits → kangaroo ops ≈ **2^{full_ops}**.",
        "",
        "## Falsified / ineffective (Tier I)",
        "",
        f"- **puzzle_bounded_d1**: narrows **{falsified['puzzle_bounded_narrows_n_ge_105']}/"
        f"{falsified['puzzle_bounded_total_n_ge_105']}** keys at N≥105 (puzzle range too wide vs R₁³).",
        f"- **Wrapped CT W=7**: covers **{falsified['wrapped_w7_covers_n_ge_105']}/"
        f"{falsified['wrapped_w7_total_n_ge_105']}** at N≥105; min W grows to **>1.5M** by N=130 "
        "(tame setup O(W) kills large-W wrapped).",
        f"- **Remainder R₀/ε sub-kangaroo**: ε/R₀² variance ≈ D1/R₁² (mean ε ratio "
        f"{falsified['remainder_eps_mean_ratio']}) — no free narrowing.",
        "- **GLV split on D1**: degenerate for D1 ≪ n (one half carries full D1).",
        "",
        "## Calibrated ratio band (N=105–130 neighbors)",
        "",
        f"- `D1/R₁²` min = **{HIGH_N_D1_RATIO_MIN:.6f}** (#115)",
        f"- `D1/R₁²` max = **{HIGH_N_D1_RATIO_MAX:.6f}** (#125)",
        f"- Band width = **{(HIGH_N_D1_RATIO_MAX - HIGH_N_D1_RATIO_MIN) * 100:.1f}%** of R₁² "
        f"(**{hn_red:.1f}%** reduction on example R₁)",
        f"- LOO phase-1 (hold out one of {HIGH_N_CALIBRATION[0]}–{HIGH_N_CALIBRATION[1]}): "
        f"**{falsified['high_n_minmax_loo'][0]}/{falsified['high_n_minmax_loo'][1]}**",
        f"- LOO two-phase union: **{falsified['two_phase_union_loo'][0]}/"
        f"{falsified['two_phase_union_loo'][1]}** (100% on calibration tier)",
        "",
        "## Preset ladder (example R₁)",
        "",
        "| Preset | Reduction | Ops bits | LOO |",
        "|--------|-----------|----------|-----|",
    ]
    for row in ladder:
        if row["preset"] == "two_phase_high_n":
            lines.append(
                f"| `{row['preset']}` p1 | **{row['phase1_reduction_pct']}%** | "
                f"2^{row['phase1_ops_bits']} | {row['loo_phase1_hits']}/{row['loo_total']} |"
            )
            lines.append(
                f"| `{row['preset']}` p1+p2 | 0% (union) | "
                f"×{row['combined_ops_factor']} full | {row['loo_union_hits']}/{row['loo_total']} |"
            )
        else:
            loo = f"{row['loo_hits']}/{row['loo_total']}" if row.get("loo_total") else "—"
            red = row.get("reduction_pct", 0)
            mark = "**" if red >= 50 else ""
            lines.append(
                f"| `{row['preset']}` | {mark}{red}%{mark} | "
                f"2^{row.get('ops_bits', full_ops)} | {loo} |"
            )

    p1, _, _ = two_phase_d1_intervals(r1, c1, k_lo, k_hi)
    lines += [
        "",
        "## Recommended export",
        "",
        "```bash",
        "# Phase 1 only (~54% narrower D1, LOO 4/6 on N=105–130)",
        "python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset high_n_minmax",
        "",
        "# Two-phase: run phase 1 manifest, then phase 2 complement if miss",
        "python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset two_phase_high_n --d1-phase 1",
        "python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset two_phase_high_n --d1-phase 2",
        "```",
        "",
        "### Cost sketch (96 narrow slots, 4× RTX 4090)",
        "",
        f"- Full D1: **{_cost_text(slot_cost_full)}** (~2^{slot_cost_full['ops_bits_per_slot']} ops/slot)",
        f"- Narrow phase 1: **{_cost_text(slot_cost_narrow)}** "
        f"(~2^{slot_cost_narrow['ops_bits_per_slot']} ops/slot, "
        f"{interval_reduction_pct(r1, p1.d1_lo, p1.d1_hi):.0f}% width cut)",
        "",
        "**Honest caveat:** ratio band is Tier I calibration from six solved neighbors; "
        "#135 true D1/R₁² is unknown. Use `two_phase_high_n` for guaranteed coverage on the "
        "calibration tier at ~1.41× single-pass ops if both phases run.",
    ]
    return "\n".join(lines) + "\n"


def _cost_text(estimate: dict) -> str:
    cost = estimate.get("cost_usd")
    return f"${cost:.0f}" if cost is not None else "n/a (no provider price)"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/d1_narrowing_audit.md"))
    ap.add_argument("--json", type=Path, default=Path("output/d1_narrowing_audit.json"))
    args = ap.parse_args()

    r1, c1, k_lo, k_hi = _example_r1(135)
    ladder = summarize_d1_narrowing_ladder(r1, k_lo=k_lo, k_hi=k_hi, c1=c1)
    falsified = audit_falsified_methods()

    slots = build_narrow_slots(135, preset="two_phase", max_slots=96, tight_c1=True)
    cost_full = estimate_batch([s["r1"] for s in slots], num_gpus=4)

    p1, _, _ = two_phase_d1_intervals(r1, c1, k_lo, k_hi)
    p1_ops = d1_kangaroo_ops_bits(p1.d1_lo, p1.d1_hi)
    cost_narrow = {**cost_full, "ops_bits_per_slot": p1_ops}

    report = render_md(
        ladder,
        falsified,
        r1=r1,
        c1=c1,
        k_lo=k_lo,
        k_hi=k_hi,
        slot_cost_full=cost_full,
        slot_cost_narrow=cost_narrow,
    )
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    payload = {
        "puzzle": 135,
        "example_r1_bits": r1.bit_length(),
        "ladder": ladder,
        "falsified": falsified,
        "cost_full": cost_full,
        "cost_narrow_phase1": cost_narrow,
    }
    args.json.write_text(json.dumps(payload, indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
