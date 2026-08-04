#!/usr/bin/env python3
"""Regenerate output/ctheory_pipeline_results.md with the live weighted FUSED blend.

Reports Phase 1/2 anchor targets and top research jobs for #140 and #160 using the
current calibrated `fused_r2()` (weighted interval blend), so the saved results stay
consistent with the code.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import _non_interval_fused_r2, fused_r2, r2_search_window
from kangaroo_solver.hunt_plan import anchor_r2_targets
from kangaroo_solver.research import build_research_jobs
from kangaroo_solver.wrapped_export import build_anchor_slots

OUT = REPO / "output" / "ctheory_pipeline_results.md"


def section(n: int) -> list[str]:
    old = _non_interval_fused_r2(n)
    new = fused_r2(n)
    _, lo, hi = r2_search_window(n, 0.05)
    lines = [
        f"## Puzzle #{n}",
        "",
        f"- **Old fused R2 (flat / non-interval):** {old:.1f}",
        f"- **New fused R2 (weighted interval blend):** {new:.1f}",
        f"- **±5% R2 search window:** [{lo:,}, {hi:,}] ({hi - lo + 1:,} values)",
        "",
        "### Anchor targets from hunt_plan",
    ]
    for a in anchor_r2_targets(n):
        lines.append(f"- `{a.label}`: R2={a.r2:,}  ({a.source})")
    lines.extend(["", "### Build anchor slots (post-#135 GPU slots)"])
    for s in build_anchor_slots(n):
        lines.append(
            f"- id={s['id']} label={s.get('label')} r2={s['r2']:,} c1={s['c1']} "
            f"c2={s['c2']} delta2={s['delta2']} phase3_mode={s.get('phase3_mode')}"
        )
    lines.extend(["", "### Top 10 build_research_jobs (Phase 1/2 search jobs)"])
    for prio, r2, c2, label in build_research_jobs(n, 0.05)[:10]:
        lines.append(f"- prio={prio} R2={r2:,} C2={c2} label={label}")
    lines.append("")
    return lines


def main() -> int:
    out = ["# Phase 1/2/3 pipeline results for #140 and #160", ""]
    for n in (140, 160):
        out.extend(section(n))
    OUT.write_text("\n".join(out))
    print(f"Wrote {OUT}")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
