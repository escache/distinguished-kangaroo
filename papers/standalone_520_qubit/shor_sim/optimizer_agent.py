"""Bounded, evidence-first orchestration for Shor-simulation optimization.

This agent composes the existing self-improving loop. It does not modify code
or claim a general speedup: it records finite measurements and selects the next
bounded experiment to run.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence

from .loop import GenerationRecord, default_candidate_methods, self_improving_shor


@dataclass(frozen=True)
class OptimizerPolicy:
    """Explicit finite bounds and decision thresholds for the optimizer."""

    cycles: int = 3
    generations_per_cycle: int = 4
    initial_bits: int = 10
    max_bits: int = 28
    initial_trials: int = 30
    empirical_passes: int = 4
    suite_window: int = 2
    p_target: float = 0.92
    seed: int = 0
    candidates: tuple[str, ...] = ("bsgs", "kangaroo", "brent")
    method_policy: str = "ucb"
    runtime_threshold: float = 0.05
    min_method_observations: int = 2


@dataclass(frozen=True)
class MethodObservation:
    method: str
    generations: int
    mean_time_s: float
    mean_p_hat: float


@dataclass(frozen=True)
class OptimizationCycle:
    cycle: int
    seed: int
    selected_method: str
    final_bits: int
    logical_qubits: int
    physical_qubits: int
    total_wall_time_s: float
    converged: bool
    observations: tuple[MethodObservation, ...]
    next_action: str
    rationale: str


def _summarize(records: Sequence[GenerationRecord]) -> tuple[MethodObservation, ...]:
    grouped: dict[str, list[GenerationRecord]] = defaultdict(list)
    for record in records:
        grouped[record.order_method].append(record)
    return tuple(
        MethodObservation(
            method=method,
            generations=len(items),
            mean_time_s=sum(item.analysis.mean_time for item in items) / len(items),
            mean_p_hat=sum(item.analysis.p_hat for item in items) / len(items),
        )
        for method, items in sorted(grouped.items())
    )


def _merge_observations(
    prior: Sequence[MethodObservation], current: Sequence[MethodObservation]
) -> tuple[MethodObservation, ...]:
    """Combine cycle summaries using generation-weighted means."""
    grouped: dict[str, list[MethodObservation]] = defaultdict(list)
    for observation in (*prior, *current):
        grouped[observation.method].append(observation)
    return tuple(
        MethodObservation(
            method=method,
            generations=sum(item.generations for item in items),
            mean_time_s=sum(item.mean_time_s * item.generations for item in items)
            / sum(item.generations for item in items),
            mean_p_hat=sum(item.mean_p_hat * item.generations for item in items)
            / sum(item.generations for item in items),
        )
        for method, items in sorted(grouped.items())
    )


def _load_prior_observations(ledger: Path | None) -> tuple[MethodObservation, ...]:
    """Load valid prior cycle summaries from an append-only JSONL ledger."""
    if ledger is None or not ledger.exists():
        return ()
    merged: tuple[MethodObservation, ...] = ()
    for line in ledger.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
            observations = tuple(MethodObservation(**entry) for entry in item["observations"])
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
        merged = _merge_observations(merged, observations)
    return merged


def _next_action(
    records: Sequence[GenerationRecord], observations: Sequence[MethodObservation], policy: OptimizerPolicy
) -> tuple[str, str]:
    final = records[-1]
    under_observed = [o.method for o in observations if o.generations < policy.min_method_observations]
    if final.converged:
        return "stop", "underlying loop reached its configured stability criterion"
    if under_observed:
        return "collect_method_evidence", f"need {policy.min_method_observations} generations for: {', '.join(under_observed)}"
    if final.bit_length < policy.max_bits and final.analysis.mean_time < policy.runtime_threshold:
        return "scale_problem", "runtime is below threshold; test the next bounded bit-length regime"
    if final.analysis.mean_time >= policy.runtime_threshold:
        return "parallelism_probe", "runtime exceeds threshold; compare bounded serial and process-pool runs"
    return "plateau_review", "method evidence is populated and the bounded regime is stable"


def run_optimizer(
    policy: OptimizerPolicy,
    *,
    ledger: Path | None = None,
    on_cycle: Callable[[OptimizationCycle], None] | None = None,
) -> list[OptimizationCycle]:
    """Run a finite sequence of evidence-recording optimization cycles."""
    if policy.cycles < 1 or policy.generations_per_cycle < 1:
        raise ValueError("cycles and generations_per_cycle must be positive")
    available = set(default_candidate_methods())
    candidates = tuple(method for method in policy.candidates if method in available)
    if not candidates:
        raise ValueError("no requested order-finding candidates are available")
    output: list[OptimizationCycle] = []
    cumulative = _load_prior_observations(ledger)
    if ledger is not None:
        ledger.parent.mkdir(parents=True, exist_ok=True)

    for index in range(policy.cycles):
        cycle_seed = policy.seed + index
        prior_counts = {item.method: item.generations for item in cumulative}
        # Start with the least-observed method, then let the existing policy
        # explore/exploit within this cycle. This prevents every new cycle from
        # repeatedly biasing evidence toward candidates[0].
        starting_method = min(
            enumerate(candidates), key=lambda item: (prior_counts.get(item[1], 0), item[0])
        )[1]
        history, params = self_improving_shor(
            initial_bit_length=policy.initial_bits,
            max_bit=policy.max_bits,
            max_gens=policy.generations_per_cycle,
            empirical_passes=policy.empirical_passes,
            suite_window=policy.suite_window,
            p_target=policy.p_target,
            seed=cycle_seed,
            initial_trials=policy.initial_trials,
            order_method=starting_method,
            tune_methods=True,
            candidate_methods=candidates,
            method_policy=policy.method_policy,
            tune_order_steps=True,
            high_runtime_threshold=policy.runtime_threshold,
            ramp_time_threshold=policy.runtime_threshold,
            early_stop=True,
        )
        observations = _merge_observations(cumulative, _summarize(history))
        cumulative = observations
        action, rationale = _next_action(history, observations, policy)
        final = history[-1]
        cycle = OptimizationCycle(
            cycle=index + 1,
            seed=cycle_seed,
            selected_method=params.order_method,
            final_bits=final.bit_length,
            logical_qubits=final.quantum.logical_qubits,
            physical_qubits=final.quantum.physical_qubits,
            total_wall_time_s=sum(record.wall_time_s for record in history),
            converged=final.converged,
            observations=observations,
            next_action=action,
            rationale=rationale,
        )
        output.append(cycle)
        if ledger is not None:
            with ledger.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(asdict(cycle), sort_keys=True) + "\n")
        if on_cycle is not None:
            on_cycle(cycle)
        if action == "stop":
            break
    return output
