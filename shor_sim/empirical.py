"""Empirical Monte-Carlo subprocess.

Runs the core Shor procedure many times across a rolling test suite of
semiprimes, optionally in parallel via :class:`ProcessPoolExecutor`, and collects
per-run records of success, wall-clock time and observed period.
"""

from __future__ import annotations

import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Iterable, Sequence

from .core import factor_with_shor


@dataclass(frozen=True)
class EmpiricalRecord:
    """A single Monte-Carlo trial record."""

    n: int
    success: bool
    elapsed: float
    order: int | None
    classical_shortcut: bool
    reason: str


def _trial(args: tuple[int, int, int | None, str]) -> EmpiricalRecord:
    n, seed, max_order_steps, order_method = args
    rng = random.Random(seed)
    result = factor_with_shor(
        n, rng=rng, max_order_steps=max_order_steps, order_method=order_method
    )
    return EmpiricalRecord(
        n=result.n,
        success=result.success,
        elapsed=result.elapsed,
        order=result.order,
        classical_shortcut=result.classical_shortcut,
        reason=result.reason,
    )


def run_empirical_subprocess(
    test_suite: Sequence[int],
    trials: int,
    *,
    parallel: bool = False,
    max_workers: int | None = None,
    max_order_steps: int | None = None,
    order_method: str = "auto",
    chunk_size: int | None = None,
    seed: int | None = None,
) -> list[EmpiricalRecord]:
    """Execute ``trials`` Shor attempts against every ``N`` in ``test_suite``.

    Parameters
    ----------
    test_suite:
        Integers (typically semiprimes) to factor.
    trials:
        Number of independent randomised attempts per integer.
    parallel:
        If ``True`` use a :class:`ProcessPoolExecutor`; otherwise run serially.
    max_workers:
        Worker count for the process pool (defaults to ``os.cpu_count()``).
    max_order_steps:
        Optional cap on period-finding work, preventing runaway runtime on large
        bit lengths.
    order_method:
        Order-finding algorithm to use (``"bsgs"`` or ``"brent"``).
    chunk_size:
        Explicit process-pool chunk size; defaults to a heuristic split of the
        job list across workers.
    seed:
        Base seed for reproducibility; per-trial seeds are derived from it.
    """
    if trials <= 0:
        raise ValueError("trials must be positive")

    base_rng = random.Random(seed)
    jobs: list[tuple[int, int, int | None, str]] = []
    for n in test_suite:
        for _ in range(trials):
            jobs.append(
                (n, base_rng.randrange(2**31), max_order_steps, order_method)
            )

    if not jobs:
        return []

    if parallel and len(jobs) > 1:
        workers = max_workers or os.cpu_count() or 1
        # Chunk jobs so each worker handles a batch per IPC round-trip; mapping
        # one tiny trial per task otherwise dominates runtime with overhead.
        chunksize = (
            max(1, chunk_size)
            if chunk_size is not None
            else max(1, len(jobs) // (workers * 4))
        )
        with ProcessPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(_trial, jobs, chunksize=chunksize))
    return [_trial(job) for job in jobs]


def success_rate(records: Iterable[EmpiricalRecord]) -> float:
    """Fraction of records that successfully produced a non-trivial factor."""
    records = list(records)
    if not records:
        return 0.0
    return sum(1 for r in records if r.success) / len(records)
