"""Improvement subprocess.

Two coupled policies run per generation:

* **Trial count** -- rule-based hill-climbing: if the empirical success rate
  falls below a fraction of the target, increase trials toward the
  mathematically optimal value; if success comfortably exceeds the target and
  runtime is high, reduce trials.
* **Order-finding method** -- a greedy bandit over the candidate methods: every
  unmeasured candidate is tried once, after which the fastest method whose
  measured ``p_hat`` still reaches ``p_target`` at the chosen trial count wins.

The policy converges quickly to a stable, mathematically justified operating
point.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Mapping, Sequence

from .analysis import AnalysisResult

# Below this resolution, scheduler and timer noise dominate method comparison on
# the small instances used for control-loop exploration. Treating sub-resolution
# differences as wins makes UCB decisions non-reproducible and overstates speed.
_METHOD_TIME_RESOLUTION_S = 1e-4


def _comparison_time(value: float) -> float:
    """Conservatively quantize a timing before method-policy comparisons."""
    return round(max(0.0, value) / _METHOD_TIME_RESOLUTION_S) * _METHOD_TIME_RESOLUTION_S


@dataclass(frozen=True)
class MethodStats:
    """Accumulated per-method measurements used by the bandit search."""

    method: str
    samples: int = 0
    mean_time: float = 0.0
    p_hat: float = 0.0

    def updated(self, mean_time: float, p_hat: float, *, alpha: float = 0.5) -> "MethodStats":
        """Fold a new measurement in with exponential weighting."""
        if self.samples == 0:
            return replace(self, samples=1, mean_time=mean_time, p_hat=p_hat)
        return replace(
            self,
            samples=self.samples + 1,
            mean_time=alpha * mean_time + (1 - alpha) * self.mean_time,
            p_hat=alpha * p_hat + (1 - alpha) * self.p_hat,
        )


@dataclass(frozen=True)
class ImprovementResult:
    """Outcome of one improvement step."""

    old_trials: int
    new_trials: int
    delta: int
    reason: str
    old_method: str = "auto"
    new_method: str = "auto"
    method_reason: str = "unchanged: method tuning disabled"
    old_max_order_steps: int | None = None
    new_max_order_steps: int | None = None
    order_steps_reason: str = "disabled: order-step tuning disabled"


def select_method(
    current_method: str,
    stats: Mapping[str, MethodStats],
    *,
    candidates: Sequence[str],
    trials: int,
    p_target: float,
    method_policy: str = "greedy",
    ucb_c: float = math.sqrt(2),
) -> tuple[str, str]:
    """Pick the fastest candidate method that still reaches ``p_target``.

    Unmeasured candidates are explored first (one per call, in ``candidates``
    order) so the search has a cost/quality estimate for every option before it
    commits. Once every candidate has been measured the fastest feasible one is
    chosen; if none is feasible the most reliable one is kept instead.
    """
    if method_policy not in {"greedy", "ucb"}:
        raise ValueError(f"unknown method policy: {method_policy!r}")
    if not candidates:
        return current_method, "unchanged: no candidate methods"

    for method in candidates:
        entry = stats.get(method)
        if entry is None or entry.samples == 0:
            return method, f"explore: no measurement yet for {method!r}"

    feasible = [
        stats[m]
        for m in candidates
        if 1.0 - (1.0 - stats[m].p_hat) ** max(1, trials) >= p_target
    ]
    if method_policy == "ucb":
        fastest_time = min((_comparison_time(entry.mean_time) for entry in feasible), default=0.0)
        epsilon = 1e-12
        total_samples = max(1, sum(stats[m].samples for m in candidates))

        def score(entry: MethodStats) -> float:
            reward = 0.0
            if entry in feasible:
                reward = fastest_time / max(_comparison_time(entry.mean_time), epsilon)
            bonus = ucb_c * math.sqrt(
                math.log(total_samples) / max(1, entry.samples)
            )
            return reward + bonus

        best = min(
            candidates,
            key=lambda method: (-score(stats[method]), method),
        )
        reason = f"ucb: selected {best!r} (score {score(stats[best]):.3f})"
        if best == current_method:
            reason = f"stable: {reason}"
        return best, reason

    if feasible:
        best = min(feasible, key=lambda s: (_comparison_time(s.mean_time), s.method))
        reason = f"exploit: fastest feasible method ({best.mean_time*1e3:.3f}ms/trial)"
    else:
        best = max((stats[m] for m in candidates), key=lambda s: (s.p_hat, -s.mean_time))
        reason = "fallback: no candidate meets p_target; keeping most reliable"
    if best.method == current_method:
        reason = f"stable: {reason}"
    return best.method, reason


def improve_parameters(
    current_trials: int,
    analysis: AnalysisResult,
    *,
    success_margin: float = 0.98,
    high_runtime_threshold: float = 0.05,
    min_trials: int = 1,
    max_trials: int = 100_000,
    relax_factor: float = 0.9,
    current_method: str = "auto",
    method_stats: Mapping[str, MethodStats] | None = None,
    candidate_methods: Sequence[str] | None = None,
    method_policy: str = "greedy",
    ucb_c: float = math.sqrt(2),
    current_max_order_steps: int | None = None,
    mean_order: float | None = None,
    tune_order_steps: bool = False,
    order_steps_shrink: float = 0.7,
    order_steps_grow: float = 1.5,
    order_steps_floor: int = 1,
) -> ImprovementResult:
    """Adjust ``current_trials`` (and optionally the method) based on ``analysis``.

    Parameters
    ----------
    success_margin:
        Fraction of ``p_target`` below which we consider the achievable aggregate
        success too low.
    high_runtime_threshold:
        Mean per-trial runtime (seconds) above which trial reduction is allowed
        once the target is comfortably met.
    relax_factor:
        Multiplicative shrink applied when safely reducing trials.
    current_method / method_stats / candidate_methods:
        Enable the greedy method search. When ``candidate_methods`` is omitted
        the method is left untouched, preserving the trials-only behaviour.
    """
    optimal = analysis.optimal_trials
    target = analysis.p_target

    # Optimal can be +inf when p_hat collapsed to ~0; clamp toward the ceiling.
    if optimal == float("inf") or optimal > max_trials:
        optimal = max_trials

    # Aggregate (task-level) success achievable with the current trial count,
    # derived from the per-attempt probability estimate. This is the quantity
    # that must meet ``p_target`` -- comparing the raw *per-attempt* rate would
    # make the optimiser creep upward indefinitely.
    achieved = 1.0 - (1.0 - analysis.p_hat) ** current_trials

    new_trials = current_trials
    reason = "stable: aggregate success meets target"

    if achieved < success_margin * target:
        # Under-provisioned: climb toward the mathematical optimum.
        new_trials = max(current_trials + 1, optimal)
        reason = "increase: aggregate success below target"
    elif (
        achieved >= target
        and analysis.mean_time > high_runtime_threshold
        and current_trials > optimal
    ):
        # Over-provisioned and slow: relax toward the optimum.
        relaxed = int(current_trials * relax_factor)
        new_trials = max(optimal, min_trials, relaxed)
        reason = "decrease: target exceeded and runtime high"
    elif current_trials < optimal:
        # Track the optimum upward when the conservative estimate demands more
        # trials at harder sizes.
        new_trials = optimal
        reason = "align: converge to mathematical optimum"

    new_trials = int(max(min_trials, min(max_trials, new_trials)))

    if candidate_methods:
        new_method, method_reason = select_method(
            current_method,
            method_stats or {},
            candidates=candidate_methods,
            trials=new_trials,
            p_target=target,
            method_policy=method_policy,
            ucb_c=ucb_c,
        )
    else:
        new_method = current_method
        method_reason = "unchanged: method tuning disabled"

    old_max_order_steps = current_max_order_steps
    new_max_order_steps = current_max_order_steps
    order_steps_reason = "disabled: order-step tuning disabled"
    if tune_order_steps:
        floor = max(1, int(order_steps_floor))
        ceiling = 1_000_000
        initial = None
        if current_max_order_steps is None and mean_order is not None:
            initial = max(floor, int(math.ceil(mean_order * 4)))
            new_max_order_steps = min(ceiling, initial)
            order_steps_reason = "initialize: cap from observed mean order"
        elif current_max_order_steps is None:
            order_steps_reason = "hold: no observed mean order for initialization"

        if current_max_order_steps is not None:
            current = max(floor, int(current_max_order_steps))
            if achieved >= target and analysis.mean_time > high_runtime_threshold:
                new_max_order_steps = max(
                    floor, min(ceiling, int(math.ceil(current * order_steps_shrink)))
                )
                order_steps_reason = "decrease: target met and runtime high"
            elif achieved < success_margin * target:
                new_max_order_steps = max(
                    floor, min(ceiling, int(math.ceil(current * order_steps_grow)))
                )
                order_steps_reason = "increase: aggregate success below target"
            else:
                new_max_order_steps = current
                order_steps_reason = "stable: order-step cap within target"
        elif initial is not None and achieved < success_margin * target:
            order_steps_reason = "initialize: cap from observed mean order"

    return ImprovementResult(
        old_trials=current_trials,
        new_trials=new_trials,
        delta=new_trials - current_trials,
        reason=reason,
        old_method=current_method,
        new_method=new_method,
        method_reason=method_reason,
        old_max_order_steps=old_max_order_steps,
        new_max_order_steps=new_max_order_steps,
        order_steps_reason=order_steps_reason,
    )
