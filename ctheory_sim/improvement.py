"""Improvement subprocess — rule-based tuning of C-Theory hunt parameters."""

from __future__ import annotations

from dataclasses import dataclass

from .analysis import AnalysisResult


@dataclass(frozen=True)
class Parameters:
    """Mutable operating parameters tuned by the improvement subprocess."""

    max_delta2_hints: int = 16
    r2_pct: float = 0.03
    max_slots: int = 96
    tier: str = "focus"


@dataclass(frozen=True)
class ImprovementResult:
    """Outcome of one improvement step."""

    old_params: Parameters
    new_params: Parameters
    reason: str


def improve_parameters(
    current: Parameters,
    analysis: AnalysisResult,
    *,
    success_margin: float = 0.95,
    high_cost_slot_threshold: int = 128,
    min_delta2: int = 8,
    max_delta2: int = 32,
    min_r2_pct: float = 0.01,
    max_r2_pct: float = 0.08,
    relax_factor: float = 0.9,
) -> ImprovementResult:
    """Adjust hunt parameters based on blind simulation analysis.

    Policy (mirrors :mod:`shor_sim.improvement`):

    * if full-slot success is below ``success_margin * p_target``, widen R2
      window and/or increase Δ2 hint cap toward the mathematical optimum;
    * if success comfortably exceeds target and estimated slot cost is high,
      tighten parameters toward the optimum;
    * otherwise hold stable.
    """
    target = analysis.p_target
    achieved = analysis.p_hat
    new = Parameters(
        max_delta2_hints=current.max_delta2_hints,
        r2_pct=current.r2_pct,
        max_slots=current.max_slots,
        tier=current.tier,
    )
    reason = "stable: success meets target"

    opt_d2 = max(min_delta2, min(max_delta2, analysis.optimal_delta2_hints))
    opt_r2 = max(min_r2_pct, min(max_r2_pct, analysis.optimal_r2_pct))

    if achieved < success_margin * target:
        new = Parameters(
            max_delta2_hints=min(max_delta2, max(current.max_delta2_hints + 2, opt_d2)),
            r2_pct=min(max_r2_pct, max(current.r2_pct, opt_r2)),
            max_slots=current.max_slots,
            tier=_widen_tier(current.tier),
        )
        reason = "increase: blind full-slot success below target"
    elif (
        achieved >= target
        and analysis.estimated_slots > high_cost_slot_threshold
        and (current.max_delta2_hints > opt_d2 or current.r2_pct > opt_r2)
    ):
        new = Parameters(
            max_delta2_hints=max(opt_d2, int(current.max_delta2_hints * relax_factor)),
            r2_pct=max(opt_r2, current.r2_pct * relax_factor),
            max_slots=max(32, int(current.max_slots * relax_factor)),
            tier=current.tier,
        )
        reason = "decrease: target exceeded and slot cost high"
    elif current.max_delta2_hints < opt_d2 or current.r2_pct < opt_r2:
        new = Parameters(
            max_delta2_hints=min(max_delta2, max(current.max_delta2_hints, opt_d2)),
            r2_pct=min(max_r2_pct, max(current.r2_pct, opt_r2)),
            max_slots=current.max_slots,
            tier=current.tier,
        )
        reason = "align: converge to analytical optimum"

    new = Parameters(
        max_delta2_hints=max(min_delta2, min(max_delta2, new.max_delta2_hints)),
        r2_pct=max(min_r2_pct, min(max_r2_pct, new.r2_pct)),
        max_slots=new.max_slots,
        tier=new.tier,
    )

    return ImprovementResult(old_params=current, new_params=new, reason=reason)


_TIER_ORDER = ("minimal", "focus", "quick", "normal", "wide")


def _widen_tier(tier: str) -> str:
    try:
        idx = _TIER_ORDER.index(tier)
    except ValueError:
        return tier
    return _TIER_ORDER[min(idx + 1, len(_TIER_ORDER) - 1)]
