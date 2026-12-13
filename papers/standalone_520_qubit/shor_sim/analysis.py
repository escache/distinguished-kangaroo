"""Mathematical analysis subprocess.

Aggregates empirical statistics (mean / standard deviation of runtime, average
observed period) and derives, in closed form, the minimal number of trials ``k``
needed to reach a target overall success probability.

The reliability constraint is

    1 - (1 - p_hat)^k >= p_target,

which rearranges to the closed-form expression

    k = ceil( ln(1 - p_target) / ln(1 - p_hat) ).

Because a single generation's batch is small, the raw per-generation estimate is
noisy. :func:`analyse` therefore accepts a ``prior_p_hat`` (typically an
exponentially weighted moving average over previous generations, see
:func:`ewma`) and blends it with the current observation before deriving ``k``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

try:  # numpy is used for aggregation as in the report, with a pure fallback.
    import numpy as _np

    _HAVE_NUMPY = True
except Exception:  # pragma: no cover
    _np = None
    _HAVE_NUMPY = False

from .empirical import EmpiricalRecord


@dataclass(frozen=True)
class AnalysisResult:
    """Statistical and closed-form analysis of an empirical batch."""

    n_records: int
    success_rate: float
    p_hat: float
    optimal_trials: int
    p_target: float
    mean_time: float
    std_time: float
    mean_order: float | None
    raw_p_hat: float = 0.0


def _wilson_lower_bound(successes: int, n: int, z: float = 1.96) -> float:
    """Conservative (lower) Wilson score bound on the success probability."""
    if n == 0:
        return 0.0
    phat = successes / n
    denom = 1.0 + z * z / n
    centre = phat + z * z / (2 * n)
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n)
    return max(0.0, (centre - margin) / denom)


def optimal_trial_count(p_hat: float, p_target: float = 0.92) -> int:
    """Minimal trials ``k`` so that ``1 - (1 - p_hat)^k >= p_target``."""
    if not 0.0 < p_target < 1.0:
        raise ValueError("p_target must lie in (0, 1)")
    if p_hat <= 0.0:
        return math.inf  # type: ignore[return-value]
    if p_hat >= 1.0:
        return 1
    k = math.log(1.0 - p_target) / math.log(1.0 - p_hat)
    return max(1, math.ceil(k))


def ewma(values: Sequence[float], alpha: float = 0.5) -> float | None:
    """Exponentially weighted moving average of ``values`` (recent weighted most).

    ``alpha`` is the weight of the newest sample; ``1 - alpha`` decays the
    accumulated history. Returns ``None`` for an empty sequence.
    """
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha must lie in (0, 1]")
    smoothed: float | None = None
    for value in values:
        smoothed = value if smoothed is None else alpha * value + (1 - alpha) * smoothed
    return smoothed


def _mean_std(values: Sequence[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    if _HAVE_NUMPY:
        arr = _np.asarray(values, dtype=float)
        return float(arr.mean()), float(arr.std())
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    return mean, math.sqrt(var)


def analyse(
    records: Sequence[EmpiricalRecord],
    p_target: float = 0.92,
    *,
    conservative: bool = True,
    prior_p_hat: float | None = None,
    alpha: float = 0.5,
) -> AnalysisResult:
    """Aggregate empirical ``records`` and derive the optimal trial count.

    ``p_hat`` is estimated from the full (non-shortcut) Shor runs, since trivial
    classical shortcuts (even ``N``, gcd hits, perfect powers) would otherwise
    inflate the per-trial success probability of the genuine order-finding path.
    When ``conservative`` is set, the Wilson lower bound is used so the optimiser
    never under-provisions trials.

    ``prior_p_hat`` smooths the estimate across generations: the reported
    ``p_hat`` (and hence ``optimal_trials``) becomes
    ``alpha * observed + (1 - alpha) * prior_p_hat``, while ``raw_p_hat`` keeps
    the unsmoothed batch estimate.
    """
    records = list(records)
    n_total = len(records)
    overall_rate = (
        sum(1 for r in records if r.success) / n_total if n_total else 0.0
    )

    full_runs = [r for r in records if not r.classical_shortcut]
    if full_runs:
        successes = sum(1 for r in full_runs if r.success)
        n_full = len(full_runs)
    else:  # fall back to all records if every run took a shortcut
        successes = sum(1 for r in records if r.success)
        n_full = n_total

    if conservative:
        p_hat = _wilson_lower_bound(successes, n_full)
    else:
        p_hat = successes / n_full if n_full else 0.0

    # Guard against degenerate estimates that make k unstable.
    p_hat = min(max(p_hat, 1e-6), 1.0)
    raw_p_hat = p_hat
    if prior_p_hat is not None:
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must lie in (0, 1]")
        p_hat = alpha * p_hat + (1 - alpha) * prior_p_hat
        p_hat = min(max(p_hat, 1e-6), 1.0)

    times = [r.elapsed for r in records]
    mean_time, std_time = _mean_std(times)

    orders = [r.order for r in records if r.order is not None]
    mean_order = (sum(orders) / len(orders)) if orders else None

    return AnalysisResult(
        n_records=n_total,
        success_rate=overall_rate,
        p_hat=p_hat,
        optimal_trials=optimal_trial_count(p_hat, p_target),
        p_target=p_target,
        mean_time=mean_time,
        std_time=std_time,
        mean_order=mean_order,
        raw_p_hat=raw_p_hat,
    )
