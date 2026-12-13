"""Mathematical analysis subprocess for C-Theory hunt simulation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from .empirical import EmpiricalRecord


@dataclass(frozen=True)
class AnalysisResult:
    """Statistical analysis of an empirical hunt-simulation batch."""

    n_records: int
    success_rate: float
    r2_hit_rate: float
    delta2_hit_rate: float
    c1_hit_rate: float
    p_hat: float
    optimal_delta2_hints: int
    optimal_r2_pct: float
    p_target: float
    mean_time: float
    std_time: float
    estimated_slots: int


def _wilson_lower_bound(successes: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    phat = successes / n
    denom = 1.0 + z * z / n
    centre = phat + z * z / (2 * n)
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n)
    return max(0.0, (centre - margin) / denom)


def optimal_delta2_hints(p_hat: float, p_target: float = 0.85) -> int:
    """Minimal Δ2 hint cap so aggregate full-slot success meets ``p_target``.

    Treats each puzzle as an independent Bernoulli trial with success
    probability ``p_hat`` (conservative estimate).  For hunt pipeline tuning
    we map hint budget linearly: more hints raise per-puzzle Δ2 coverage.
    """
    if p_hat <= 0.0:
        return 32
    if p_hat >= p_target:
        return 8
    # Heuristic: scale hints inversely with success gap
    gap = p_target - p_hat
    return max(8, min(32, math.ceil(16 + gap * 40)))


def optimal_r2_pct(p_hat: float, current: float, p_target: float = 0.85) -> float:
    """Suggest R2 search window width from blind hit rate."""
    if p_hat >= p_target:
        return max(0.01, current * 0.95)
    gap = p_target - p_hat
    return min(0.08, current + gap * 0.05)


def estimate_slot_count(r2_pct: float, n: int = 135) -> int:
    """Rough slot estimate from R2 window width (for cost attribution)."""
    from kangaroo_solver.wrapped_export import build_focus_slots

    tier = "focus"
    slots = build_focus_slots(n, max_slots=512)
    if not slots:
        return 96
    # Scale loosely with window width relative to focus default 3%
    scale = r2_pct / 0.03 if r2_pct > 0 else 1.0
    return max(1, min(512, int(len(slots) * scale)))


def analyse(
    records: Sequence[EmpiricalRecord],
    *,
    p_target: float = 0.85,
    current_r2_pct: float = 0.03,
    current_delta2: int = 16,
    conservative: bool = True,
) -> AnalysisResult:
    """Aggregate empirical records and derive optimal hunt parameters."""
    records = list(records)
    n_total = len(records)
    successes = sum(1 for r in records if r.success)
    r2_hits = sum(1 for r in records if r.r2_job_hit)
    d2_hits = sum(1 for r in records if r.delta2_hint_hit)
    c1_hits = sum(1 for r in records if r.c1_order_hit)

    overall_rate = successes / n_total if n_total else 0.0
    r2_rate = r2_hits / n_total if n_total else 0.0
    d2_rate = d2_hits / n_total if n_total else 0.0
    c1_rate = c1_hits / n_total if n_total else 0.0

    if conservative:
        p_hat = _wilson_lower_bound(successes, n_total)
    else:
        p_hat = overall_rate

    p_hat = min(max(p_hat, 1e-6), 1.0)

    times = [r.elapsed for r in records]
    if times:
        mean_time = sum(times) / len(times)
        var = sum((t - mean_time) ** 2 for t in times) / len(times)
        std_time = math.sqrt(var)
    else:
        mean_time = std_time = 0.0

    opt_delta2 = optimal_delta2_hints(p_hat, p_target)
    opt_r2 = optimal_r2_pct(p_hat, current_r2_pct, p_target)

    return AnalysisResult(
        n_records=n_total,
        success_rate=overall_rate,
        r2_hit_rate=r2_rate,
        delta2_hit_rate=d2_rate,
        c1_hit_rate=c1_rate,
        p_hat=p_hat,
        optimal_delta2_hints=opt_delta2,
        optimal_r2_pct=opt_r2,
        p_target=p_target,
        mean_time=mean_time,
        std_time=std_time,
        estimated_slots=estimate_slot_count(opt_r2),
    )
