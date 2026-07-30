"""
Data-driven tier guidance from C-Theory confidence backtest (82 solved keys).

Source: validate_ctheory_confidence.py / output/ctheory_confidence_report.md
"""

from __future__ import annotations

from typing import Literal

ExportTier = Literal["minimal", "focus", "quick", "normal", "wide"]
Goal = Literal["gpu_hunt", "blind_backtest", "budget_smoke"]

# Leave-one-out R2 hit rates on solved keys N≥40 (43 puzzles).
TIER_R2_HIT_RATES: dict[str, float] = {
    "focus": 0.209,
    "quick": 0.535,
    "normal": 0.674,
    "wide": 0.837,
}

# High-N only (N≥105, 6 puzzles).
HIGH_N_R2_HIT_RATES: dict[str, float] = {
    "quick": 0.50,
    "normal": 0.833,
    "wide": 1.0,
}

# Pollard kangaroo: ops_bits ≈ width_bits/2 + log₂(2.08).
KANGAROO_SQRT_OFFSET = 1.06

# Expected completion multiplier vs mean √-law ops (GPU batch planning).
COMPLETION_FACTOR = 2.5

# CPU smoke cap — covers <0.001% of one #135 D1 slot.
CPU_SMOKE_MAX_STEPS = 500_000_000

# Puzzle #135 validated anchors (confidence report §5).
PUZZLE135_FUSED_R2 = 31_341.5
PUZZLE135_TRAILING_R2 = 32_003
PUZZLE135_TRAILING_DELTA2 = 55_703_163


def recommend_tier(*, goal: Goal = "gpu_hunt") -> ExportTier:
    """
    Pick export/hunt tier from backtest evidence.

    - gpu_hunt: focus (TRAILING + S3 anchors) — intentional #135 bet, not blind LOO
    - blind_backtest: normal ±3% — 67% hit on solved keys, 83% for N≥105
    - budget_smoke: minimal — single TRAILING slot (see gpu_cost.py)
    """
    if goal == "budget_smoke":
        return "minimal"
    if goal == "blind_backtest":
        return "normal"
    return "focus"


def tier_guidance_lines(*, n: int = 135) -> list[str]:
    """Human-readable tier notes for logs and playbooks."""
    return [
        "Confidence-backed tier guidance (82-key backtest):",
        f"  focus anchors: {TIER_R2_HIT_RATES['focus']:.0%} blind R2 hit "
        "(#135-targeted: TRAILING R2=32003, S3 lattice)",
        f"  normal ±3%:    {TIER_R2_HIT_RATES['normal']:.0%} blind R2 hit "
        f"({HIGH_N_R2_HIT_RATES['normal']:.0%} for N≥105)",
        f"  wide ±5%:      {TIER_R2_HIT_RATES['wide']:.0%} blind R2 hit",
        f"  #135 TRAILING R2={PUZZLE135_TRAILING_R2:,} in normal ±3% window: True",
        f"  #135 phase-3: d1_kangaroo ~2^47 ops/slot; CPU cap covers "
        f"<0.001% — GPU required",
        f"  Δ2 cube-root estimate: 0% exact at N≥100 — use strategic ratio hints",
    ]


def log_tier_guidance(*, n: int = 135, log_fn=print) -> None:
    for line in tier_guidance_lines(n=n):
        log_fn(line)
