"""The autonomous self-improving loop.

For each generation the loop:

1. ramps the target bit length up by one (capped at ``max_bit``) and refreshes a
   small rolling test suite of semiprimes,
2. runs the empirical Monte-Carlo subprocess,
3. performs mathematical analysis (``p_hat`` and optimal trial count), and
4. applies the rule-based improvement subprocess to the trial count.

A per-generation record (parameters, analysis, quantum resource estimate) is
accumulated and returned.
"""

from __future__ import annotations

import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from .analysis import AnalysisResult, analyse
from .core import generate_semiprime
from .empirical import run_empirical_subprocess
from .improvement import ImprovementResult, improve_parameters
from .quantum import QuantumResourceEstimate, estimate_quantum_resources


@dataclass
class Parameters:
    """Mutable operating parameters tuned by the improvement subprocess."""

    trials: int = 30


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


def self_improving_shor(
    initial_bit_length: int = 10,
    *,
    p_target: float = 0.92,
    max_gens: int = 20,
    max_bit: int = 28,
    empirical_passes: int = 8,
    suite_window: int = 3,
    parallel: bool = False,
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
    on_generation:
        Optional callback invoked after each generation (e.g. JSONL logger).
    """
    rng = random.Random(seed)
    params = Parameters(trials=max(1, initial_trials))
    current_bit = initial_bit_length
    suite: deque[int] = deque(maxlen=max(1, suite_window))
    history: list[GenerationRecord] = []

    for gen in range(1, max_gens + 1):
        if current_bit < max_bit:
            current_bit += 1
        primary_n = generate_semiprime(current_bit, rng=rng)
        suite.append(primary_n)

        # Top the suite up with extra semiprimes at the current size so the
        # empirical subprocess always sees ``empirical_passes`` instances.
        test_suite = list(suite)
        while len(test_suite) < empirical_passes:
            test_suite.append(generate_semiprime(current_bit, rng=rng))

        t0 = time.perf_counter()
        records = run_empirical_subprocess(
            test_suite,
            params.trials,
            parallel=parallel,
            max_order_steps=max_order_steps,
            order_method=order_method,
            seed=rng.randrange(2**31),
        )
        wall_time_s = time.perf_counter() - t0
        analysis = analyse(records, p_target=p_target)
        improvement = improve_parameters(
            params.trials,
            analysis,
            success_margin=success_margin,
            high_runtime_threshold=high_runtime_threshold,
            min_trials=min_trials,
            max_trials=max_trials,
            relax_factor=relax_factor,
        )
        params.trials = improvement.new_trials
        quantum = estimate_quantum_resources(current_bit)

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
            order_method=order_method,
        )
        history.append(record)
        if on_generation is not None:
            on_generation(record)

        if verbose:
            aggregate = 1.0 - (1.0 - analysis.p_hat) ** improvement.old_trials
            print(
                f"gen {gen:>2} | bits {current_bit:>2} | N={primary_n} | "
                f"trials {improvement.old_trials}->{params.trials} | "
                f"agg-success {aggregate:.3f} | "
                f"per-trial {analysis.success_rate:.3f} | "
                f"p_hat {analysis.p_hat:.3f} | "
                f"opt {analysis.optimal_trials} | "
                f"t/trial {analysis.mean_time*1e3:.2f}ms | "
                f"wall {wall_time_s:.3f}s | "
                f"logical-qubits {quantum.logical_qubits}"
            )

    return history, params
