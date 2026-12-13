"""The autonomous self-improving loop for the C-Theory hunt pipeline."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from kangaroo_solver.puzzle_db import PuzzleTarget

from .analysis import AnalysisResult, analyse
from .empirical import EmpiricalRecord, build_test_suite, run_empirical_subprocess
from .improvement import ImprovementResult, Parameters, improve_parameters


@dataclass
class GenerationRecord:
    """Summary of a single self-improvement generation."""

    generation: int
    min_n: int
    max_n: int
    params: Parameters
    analysis: AnalysisResult
    improvement: ImprovementResult
    test_suite: list[int] = field(default_factory=list)
    wall_time_s: float = 0.0


def _ramp_min_n(generation: int, initial_min_n: int, max_min_n: int) -> int:
    """Increase difficulty by raising the minimum puzzle N each generation."""
    return min(max_min_n, initial_min_n + generation - 1)


def self_improving_ctheory(
    *,
    initial_min_n: int = 67,
    max_min_n: int = 105,
    max_n: int = 130,
    p_target: float = 0.85,
    max_gens: int = 12,
    suite_window: int = 4,
    verbose: bool = False,
    initial_params: Parameters | None = None,
    success_margin: float = 0.95,
    high_cost_slot_threshold: int = 128,
    on_generation: Callable[[GenerationRecord], None] | None = None,
) -> tuple[list[GenerationRecord], Parameters]:
    """Run the autonomous self-improving C-Theory hunt loop.

    Each generation:

    1. ramps ``min_n`` upward (capped at ``max_min_n``) to stress harder puzzles,
    2. runs blind hunt simulation on a rolling suite of solved keys,
    3. analyses full-slot recovery rate with Wilson lower bound, and
    4. tunes ``max_delta2_hints``, ``r2_pct``, and tier via rule-based improvement.
    """
    params = initial_params or Parameters()
    history: list[GenerationRecord] = []
    recent_ns: deque[int] = deque(maxlen=max(1, suite_window))

    for gen in range(1, max_gens + 1):
        min_n = _ramp_min_n(gen, initial_min_n, max_min_n)
        suite = build_test_suite(
            min_n=min_n,
            max_n=max_n,
            suite_window=suite_window,
            recent_ns=list(recent_ns) if recent_ns else None,
        )
        if not suite:
            break

        for p in suite:
            recent_ns.append(p.number)

        t0 = time.perf_counter()
        records: list[EmpiricalRecord] = run_empirical_subprocess(
            suite,
            tier=params.tier,
            max_delta2=params.max_delta2_hints,
            r2_pct=params.r2_pct,
        )
        wall_time_s = time.perf_counter() - t0

        analysis = analyse(
            records,
            p_target=p_target,
            current_r2_pct=params.r2_pct,
            current_delta2=params.max_delta2_hints,
        )
        improvement = improve_parameters(
            params,
            analysis,
            success_margin=success_margin,
            high_cost_slot_threshold=high_cost_slot_threshold,
        )
        params = improvement.new_params

        record = GenerationRecord(
            generation=gen,
            min_n=min_n,
            max_n=max_n,
            params=params,
            analysis=analysis,
            improvement=improvement,
            test_suite=[p.number for p in suite],
            wall_time_s=wall_time_s,
        )
        history.append(record)
        if on_generation is not None:
            on_generation(record)

        if verbose:
            print(
                f"gen {gen:>2} | N≥{min_n:>3} | tier {params.tier:>7} | "
                f"Δ2 {improvement.old_params.max_delta2_hints}"
                f"->{params.max_delta2_hints} | "
                f"r2% {improvement.old_params.r2_pct:.3f}"
                f"->{params.r2_pct:.3f} | "
                f"success {analysis.success_rate:.3f} | "
                f"p_hat {analysis.p_hat:.3f} | "
                f"slots~{analysis.estimated_slots} | "
                f"wall {wall_time_s:.3f}s | "
                f"{improvement.reason}"
            )

    return history, params
