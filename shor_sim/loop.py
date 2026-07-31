"""The autonomous self-improving loop.

For each generation the loop:

1. ramps the target bit length (adaptively, based on the previous generation's
   per-trial runtime, or by a fixed +1 step) and refreshes a small rolling test
   suite of semiprimes,
2. runs the empirical Monte-Carlo subprocess with the current parameters,
3. performs mathematical analysis (``p_hat``, smoothed across history, and the
   optimal trial count), and
4. applies the improvement subprocess, which tunes both the trial count and the
   order-finding method.

A per-generation record (parameters, analysis, quantum resource estimate) is
accumulated and returned. The loop can stop early once trials, ``p_hat`` and the
chosen method plateau.
"""

from __future__ import annotations

import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Sequence

from .analysis import AnalysisResult, analyse, ewma
from .core import ORDER_METHODS, generate_semiprime, rust_available
from .empirical import run_empirical_subprocess
from .improvement import ImprovementResult, MethodStats, improve_parameters
from .quantum import QuantumResourceEstimate, estimate_quantum_resources


@dataclass
class Parameters:
    """Mutable operating parameters tuned by the improvement subprocess."""

    trials: int = 30
    order_method: str = "auto"
    max_order_steps: int | None = None
    parallel: bool = False
    max_workers: int | None = None
    chunk_size: int | None = None


@dataclass
class GenerationRecord:
    """Summary of a single self-improvement generation."""

    generation: int
    bit_length: int
    primary_n: int
    trials: int
    analysis: AnalysisResult
    improvement: ImprovementResult
    quantum: QuantumResourceEstimate
    test_suite: list[int] = field(default_factory=list)
    wall_time_s: float = 0.0
    order_method: str = "auto"
    bit_step: int = 1
    converged: bool = False


def default_candidate_methods() -> list[str]:
    """Order-finding methods usable on this machine (drops absent ``rust``)."""
    return [m for m in ORDER_METHODS if m != "rust" or rust_available()]


def adaptive_bit_step(
    mean_time: float,
    *,
    threshold: float,
    max_step: int,
) -> int:
    """Bit-length increment for the next generation.

    The ramp is aggressive while the measured per-trial runtime is a small
    fraction of ``threshold`` and decays to a single bit as runtime approaches
    it; at or above the threshold the bit length is held so the loop can keep
    optimising at a size it can actually afford.
    """
    max_step = max(1, max_step)
    if threshold <= 0.0:
        return 1
    if mean_time >= threshold:
        return 0
    ratio = mean_time / threshold
    if ratio <= 0.1:
        return max_step
    if ratio <= 0.25:
        return max(1, max_step // 2)
    if ratio <= 0.5:
        return max(1, max_step // 4)
    return 1


def self_improving_shor(
    initial_bit_length: int = 10,
    *,
    p_target: float = 0.92,
    max_gens: int = 20,
    max_bit: int = 28,
    empirical_passes: int = 8,
    suite_window: int = 3,
    parallel: bool = False,
    max_workers: int | None = None,
    chunk_size: int | None = None,
    max_order_steps: int | None = None,
    order_method: str = "auto",
    seed: int | None = None,
    verbose: bool = False,
    initial_trials: int = 30,
    success_margin: float = 0.98,
    high_runtime_threshold: float = 0.05,
    min_trials: int = 1,
    max_trials: int = 100_000,
    relax_factor: float = 0.9,
    tune_methods: bool = False,
    candidate_methods: Sequence[str] | None = None,
    method_policy: str = "greedy",
    ucb_c: float = math.sqrt(2),
    tune_order_steps: bool = False,
    order_steps_shrink: float = 0.7,
    order_steps_grow: float = 1.5,
    order_steps_floor: int = 1,
    smooth_p_hat: bool = True,
    p_hat_alpha: float = 0.5,
    early_stop: bool = False,
    patience: int = 3,
    stability_tol: float = 0.01,
    adaptive_ramp: bool = True,
    max_bit_step: int = 4,
    ramp_time_threshold: float = 0.05,
    on_generation: Callable[[GenerationRecord], None] | None = None,
) -> tuple[list[GenerationRecord], Parameters]:
    """Run the autonomous self-improving Shor simulation.

    Parameters
    ----------
    initial_bit_length:
        Starting bit length of the primary integer ``N``.
    p_target:
        Target overall success probability (default ``0.92``).
    max_gens:
        Number of generations to run.
    max_bit:
        Cap on bit length for practical execution.
    empirical_passes:
        Number of distinct semiprimes per generation handled by the empirical
        subprocess (the rolling suite is built from recent sizes).
    suite_window:
        Size of the rolling window of recent semiprimes used as the test suite.
    parallel:
        Whether the empirical subprocess uses a process pool.
    max_workers / chunk_size:
        Process-pool sizing knobs forwarded to the empirical subprocess.
    max_order_steps:
        Optional cap on period-finding work per trial.
    order_method:
        Order-finding algorithm (``"auto"``, ``"bsgs"``, ``"brent"``,
        ``"kangaroo"``, or ``"rust"``).
    seed:
        Base RNG seed for reproducibility.
    verbose:
        Print a one-line summary per generation.
    initial_trials:
        Starting trial count for generation 1.
    success_margin / high_runtime_threshold / min_trials / max_trials / relax_factor:
        Forwarded to :func:`improve_parameters`.
        tune_methods:
        Let the improvement subprocess search over ``candidate_methods`` for the
        fastest order-finding method that still reaches ``p_target``.
        candidate_methods:
            Methods considered when ``tune_methods`` is set (default: every method
            available on this machine).
        method_policy / ucb_c:
            Method-selection policy and exploration strength when method tuning is
            enabled.
        tune_order_steps / order_steps_shrink / order_steps_grow / order_steps_floor:
            Enable and configure adaptive tuning of the period-finding step cap.
    smooth_p_hat / p_hat_alpha:
        Blend each generation's noisy batch estimate with an exponentially
        weighted moving average over previous generations before deriving the
        optimal trial count. ``p_hat_alpha`` is the weight of the newest batch.
    early_stop / patience / stability_tol:
        Stop once trials, method and ``p_hat`` (within ``stability_tol``) have
        been unchanged for ``patience`` consecutive generations.
    adaptive_ramp / max_bit_step / ramp_time_threshold:
        Ramp bit length by up to ``max_bit_step`` while per-trial runtime is far
        below ``ramp_time_threshold``, slowing to +1 (and then holding) as it
        approaches. Set ``adaptive_ramp=False`` for the legacy +1-per-generation
        behaviour.
    on_generation:
        Optional callback invoked after each generation (e.g. JSONL logger).
    """
    rng = random.Random(seed)
    params = Parameters(
        trials=max(1, initial_trials),
        order_method=order_method,
        max_order_steps=max_order_steps,
        parallel=parallel,
        max_workers=max_workers,
        chunk_size=chunk_size,
    )
    candidates: list[str] | None = None
    if tune_methods:
        candidates = (
            list(candidate_methods)
            if candidate_methods is not None
            else default_candidate_methods()
        )
    method_stats: dict[str, MethodStats] = {}
    current_bit = initial_bit_length
    suite: deque[int] = deque(maxlen=max(1, suite_window))
    history: list[GenerationRecord] = []
    stable_gens = 0
    bit_step = 1

    for gen in range(1, max_gens + 1):
        if history:
            bit_step = (
                adaptive_bit_step(
                    history[-1].analysis.mean_time,
                    threshold=ramp_time_threshold,
                    max_step=max_bit_step,
                )
                if adaptive_ramp
                else 1
            )
        current_bit = min(max_bit, current_bit + bit_step)
        primary_n = generate_semiprime(current_bit, rng=rng)
        suite.append(primary_n)

        # Top the suite up with extra semiprimes at the current size so the
        # empirical subprocess always sees ``empirical_passes`` instances.
        test_suite = list(suite)
        while len(test_suite) < empirical_passes:
            test_suite.append(generate_semiprime(current_bit, rng=rng))

        run_method = params.order_method
        t0 = time.perf_counter()
        records = run_empirical_subprocess(
            test_suite,
            params.trials,
            parallel=params.parallel,
            max_workers=params.max_workers,
            chunk_size=params.chunk_size,
            max_order_steps=params.max_order_steps,
            order_method=run_method,
            seed=rng.randrange(2**31),
        )
        wall_time_s = time.perf_counter() - t0
        prior = (
            ewma([r.analysis.raw_p_hat for r in history], p_hat_alpha)
            if smooth_p_hat and history
            else None
        )
        analysis = analyse(
            records, p_target=p_target, prior_p_hat=prior, alpha=p_hat_alpha
        )
        method_stats[run_method] = method_stats.get(
            run_method, MethodStats(run_method)
        ).updated(analysis.mean_time, analysis.p_hat, alpha=p_hat_alpha)
        improvement = improve_parameters(
            params.trials,
            analysis,
            success_margin=success_margin,
            high_runtime_threshold=high_runtime_threshold,
            min_trials=min_trials,
            max_trials=max_trials,
            relax_factor=relax_factor,
            current_method=run_method,
            method_stats=method_stats,
            candidate_methods=candidates,
            method_policy=method_policy,
            ucb_c=ucb_c,
            current_max_order_steps=params.max_order_steps,
            mean_order=analysis.mean_order,
            tune_order_steps=tune_order_steps,
            order_steps_shrink=order_steps_shrink,
            order_steps_grow=order_steps_grow,
            order_steps_floor=order_steps_floor,
        )
        params.trials = improvement.new_trials
        params.order_method = improvement.new_method
        params.max_order_steps = improvement.new_max_order_steps
        quantum = estimate_quantum_resources(current_bit)

        previous = history[-1] if history else None
        stable = (
            previous is not None
            and improvement.delta == 0
            and improvement.new_method == previous.order_method
            and improvement.new_max_order_steps == improvement.old_max_order_steps
            and abs(analysis.p_hat - previous.analysis.p_hat) <= stability_tol
        )
        stable_gens = stable_gens + 1 if stable else 0
        converged = early_stop and stable_gens >= max(1, patience)

        record = GenerationRecord(
            generation=gen,
            bit_length=current_bit,
            primary_n=primary_n,
            trials=params.trials,
            analysis=analysis,
            improvement=improvement,
            quantum=quantum,
            test_suite=test_suite,
            wall_time_s=wall_time_s,
            order_method=run_method,
            bit_step=bit_step,
            converged=converged,
        )
        history.append(record)
        if on_generation is not None:
            on_generation(record)

        if verbose:
            aggregate = 1.0 - (1.0 - analysis.p_hat) ** improvement.old_trials
            cumulative = sum(r.wall_time_s for r in history) + wall_time_s
            print(
                f"gen {gen:>2} | bits {current_bit:>2} | N={primary_n} | "
                f"step +{bit_step} | "
                f"trials {improvement.old_trials}->{params.trials} | "
                f"agg {aggregate:.3f} | "
                f"p_hat {analysis.p_hat:.3f} | "
                f"opt {analysis.optimal_trials} | "
                f"t/trial {analysis.mean_time*1e3:.2f}ms | "
                f"wall {wall_time_s:.3f}s | "
                f"cum {cumulative:.3f}s | "
                f"method {run_method}->{improvement.new_method} | "
                f"order_steps {params.max_order_steps} | "
                f"qubits {quantum.logical_qubits}"
            )

        if converged:
            if verbose:
                print(
                    f"converged after {gen} generations "
                    f"({stable_gens} stable generations)"
                )
            break

    return history, params
