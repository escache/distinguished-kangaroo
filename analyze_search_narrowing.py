#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_SEARCH_NARROWING
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 6 passed in 6.67s (tests/test_search_narrowing.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:31:04Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Report Tier I search-space narrowing ladder for puzzle #135.

Documents how verified constraints shrink 2429 feasible R2 values with LOO hit rates.

  python3 analyze_search_narrowing.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import fused_r2
from kangaroo_solver.research import (
    NARROW_PRESETS,
    NARROW_STRATEGIES,
    enumerate_feasible_r2_lattice,
    resolve_narrowed_r2,
    summarize_narrowing_ladder,
)
from kangaroo_solver.wrapped_export import build_narrow_slots
from kangaroo_solver.gpu_cost import estimate_batch


def render_md(rows: list[dict], slot_info: dict) -> str:
    lines = [
        "# Search space narrowing ladder (#135)",
        "",
        "Goal: **shrink** candidates using Tier I constraints with LOO validation.",
        "",
        f"Full feasible R₂ lattice: **{len(enumerate_feasible_r2_lattice(135)):,}**",
        f"FUSED R₂: **{fused_r2(135):,.2f}**",
        "",
        "| Preset | R₂ count | Reduction | LOO (N≥75) | TRAILING? |",
        "|--------|----------|-----------|------------|-----------|",
    ]
    for row in rows:
        trailing = "✓" if row.get("includes_trailing_32003") else "—"
        if row.get("includes_trailing_32003") is None:
            trailing = "n/a"
        lines.append(
            f"| `{row['preset']}` | **{row['r2_count']:,}** | {row['reduction_pct']}% | "
            f"{row['loo_hits']}/{row['loo_total']} ({row['loo_pct']}%) | {trailing} |"
        )
    lines += [
        "",
        "## Recommended GPU tiers",
        "",
        "| Tier | Preset | R₂ cap | Slots (96 cap, C1=2) |",
        "|------|--------|--------|----------------------|",
        "| `minimal` | fused_1pct | 1 | 1 |",
        "| `narrow` | **two_phase** | 1,195 | 96 distinct R₂ |",
        "| `narrow --aggressive` | fused_1pct | 626 | 96 (subset) |",
        "",
        "## Default narrow export",
        "",
        f"- Preset: `{slot_info['preset']}`",
        f"- R₂ in preset: **{slot_info['r2_count']:,}**",
        f"- Exported slots: **{slot_info['exported_slots']}**",
        f"- Raw cost (96 cap): **{_cost_text(slot_info)}** / ~{slot_info['wall_hours']:.0f}h",
        "",
        "**two_phase** = γ3=1∩FUSED±1% (626) then γ3=2∩FUSED±3%\\phase1 (569).",
        "Covers FUSED center and TRAILING band without TRAILING-first ordering.",
    ]
    return "\n".join(lines) + "\n"


def _cost_text(estimate: dict) -> str:
    cost = estimate.get("cost_usd")
    return f"${cost:.0f}" if cost is not None else "n/a (no provider price)"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/search_narrowing_ladder.md"))
    ap.add_argument("--json", type=Path, default=Path("output/search_narrowing_ladder.json"))
    args = ap.parse_args()

    rows = summarize_narrowing_ladder(135)
    slots = build_narrow_slots(135, preset="two_phase", max_slots=96, tight_c1=True)
    cost = estimate_batch([s["r1"] for s in slots], num_gpus=4)

    slot_info = {
        "preset": "two_phase",
        "r2_count": len(resolve_narrowed_r2(135, "two_phase")),
        "exported_slots": len(slots),
        "cost_usd": cost["cost_usd"],
        "wall_hours": cost["wall_hours"],
    }

    payload = {
        "presets": list(NARROW_PRESETS.keys()),
        "strategies": list(NARROW_STRATEGIES),
        "ladder": rows,
        "narrow_96_slots": slot_info,
    }
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(render_md(rows, slot_info))
    args.json.write_text(json.dumps(payload, indent=2))
    print(args.o.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
