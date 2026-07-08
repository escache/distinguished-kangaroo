#!/usr/bin/env python3
"""
Report Tier I search-space narrowing ladder for puzzle #135.

Documents how verified constraints shrink 2429 feasible R2 values.

  python3 analyze_search_narrowing.py
  python3 analyze_search_narrowing.py -o papers/snapshots/search_narrowing_ladder.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import fused_r2
from kangaroo_solver.research import (
    NARROW_PRESETS,
    enumerate_feasible_r2_lattice,
    narrow_feasible_r2_lattice,
    summarize_narrowing_ladder,
)
from kangaroo_solver.wrapped_export import build_narrow_slots
from kangaroo_solver.gpu_cost import estimate_batch


def render_md(rows: list[dict], slot_info: dict) -> str:
    lines = [
        "# Search space narrowing ladder (#135)",
        "",
        "Goal: **shrink** candidates using Tier I constraints, not only reorder.",
        "",
        f"Full feasible R₂ lattice: **{len(enumerate_feasible_r2_lattice(135)):,}**",
        f"FUSED R₂: **{fused_r2(135):,.2f}**",
        "",
        "| Preset | Filters | R₂ count | Reduction |",
        "|--------|---------|----------|-----------|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['preset']}` | {row['filters']} | **{row['r2_count']:,}** | "
            f"{row['reduction_pct']}% |"
        )
    lines += [
        "",
        "## GPU slot expansion (narrow tier)",
        "",
        f"- Preset: `{slot_info['preset']}`",
        f"- R₂ after filters: **{slot_info['r2_count']:,}**",
        f"- Exported slots (cap {slot_info['max_slots']}): **{slot_info['exported_slots']}**",
        f"- Raw cost estimate: **${slot_info['cost_usd']:.0f}** / ~{slot_info['wall_hours']:.0f}h",
        "",
        "## What does NOT narrow at #135",
        "",
        "- Levels 6–8 anchors (all S=1 — no degrees of freedom)",
        "- Puzzle-bounded D1 (still ~90 bits per slot)",
        "- Δ₂ interval from puzzle range (~30 bits width per R₂)",
        "",
        "## Recommended order",
        "",
        "1. `minimal` — 1 slot, FUSED-nearest R₂",
        "2. `narrow` — FUSED±1% + exclude γ₃=3 + C₂=0 (~626 R₂ ranks)",
        "3. `lattice` — full ranked lattice only if narrow misses",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/search_narrowing_ladder.md"))
    ap.add_argument("--json", type=Path, default=Path("output/search_narrowing_ladder.json"))
    args = ap.parse_args()

    rows = summarize_narrowing_ladder(135)
    slots = build_narrow_slots(135, max_slots=96)
    cost = estimate_batch([s["r1"] for s in slots], num_gpus=4)
    narrowed = narrow_feasible_r2_lattice(135, NARROW_PRESETS["fused_1pct"])

    slot_info = {
        "preset": "fused_1pct",
        "r2_count": len(narrowed),
        "max_slots": 96,
        "exported_slots": len(slots),
        "cost_usd": cost["cost_usd"],
        "wall_hours": cost["wall_hours"],
    }

    payload = {"ladder": rows, "narrow_96_slots": slot_info}
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(render_md(rows, slot_info))
    args.json.write_text(json.dumps(payload, indent=2))
    print(args.o.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
