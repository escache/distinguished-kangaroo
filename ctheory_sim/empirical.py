"""Empirical subprocess — blind hunt simulation on solved puzzle keys."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Sequence

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.puzzle_db import PuzzleTarget, load_puzzles
from kangaroo_solver.research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    strategic_delta2_hints,
    trailing_prime_hypothesis,
)
from kangaroo_solver.wrapped_export import tier_r2_pct


@dataclass(frozen=True)
class HuntSimResult:
    n: int
    r2: int
    c2: int
    delta2: int
    c1: int
    tier: str
    r2_job_hit: bool
    delta2_hint_hit: bool
    delta2_hint_rank: int | None
    c1_order_hit: bool
    c1_order_rank: int | None
    full_slot_hit: bool


@dataclass(frozen=True)
class EmpiricalRecord:
    """One blind hunt-simulation trial on a solved puzzle key."""

    n: int
    tier: str
    success: bool
    r2_job_hit: bool
    delta2_hint_hit: bool
    c1_order_hit: bool
    elapsed: float


def simulate_one(
    n: int,
    k: int,
    *,
    tier: str,
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
    r2_pct: float | None = None,
) -> HuntSimResult:
    """Blind hunt simulation for one solved key."""
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)

    p = next(t for t in load_puzzles() if t.number == n)
    lo, hi = p.range_min, p.range_max
    pct = r2_pct if r2_pct is not None else tier_r2_pct(tier)  # type: ignore[arg-type]

    jobs = build_research_jobs(n, pct)
    job_keys = {(j[1], j[2]) for j in jobs}
    r2_job_hit = (r2, c2) in job_keys

    hints = strategic_delta2_hints(r2, c2, lo, hi, n)
    hint_rank = next((i for i, d in enumerate(hints) if d == delta2), None)
    delta2_hint_hit = hint_rank is not None and hint_rank < max_delta2

    c1_order = c1_search_order(n)
    c1_order_hit = c1 in c1_order
    c1_order_rank = c1_order.index(c1) if c1_order_hit else None

    full_slot_hit = r2_job_hit and delta2_hint_hit and c1_order_hit

    return HuntSimResult(
        n=n,
        r2=r2,
        c2=c2,
        delta2=delta2,
        c1=c1,
        tier=tier,
        r2_job_hit=r2_job_hit,
        delta2_hint_hit=delta2_hint_hit,
        delta2_hint_rank=hint_rank,
        c1_order_hit=c1_order_hit,
        c1_order_rank=c1_order_rank,
        full_slot_hit=full_slot_hit,
    )


def _puzzle_suite(
    *,
    min_n: int,
    max_n: int,
    require_pubkey: bool = True,
) -> list[PuzzleTarget]:
    out: list[PuzzleTarget] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key:
            continue
        if require_pubkey and not p.public_key:
            continue
        if p.number < min_n or p.number > max_n:
            continue
        out.append(p)
    return out


def _simulate(
    p: PuzzleTarget,
    *,
    tier: str,
    max_delta2: int,
    r2_pct: float | None,
) -> HuntSimResult:
    k = int(p.private_key, 16)
    if tier == "minimal":
        tr2, tc2, td2, tc1 = trailing_prime_hypothesis()
        r1, c1, _ = decompose_level1(k)
        r2, c2, delta2 = decompose_level2(r1)
        hit = r2 == tr2 and c2 == tc2 and delta2 == td2 and c1 == tc1
        return HuntSimResult(
            n=p.number,
            r2=r2,
            c2=c2,
            delta2=delta2,
            c1=c1,
            tier=tier,
            r2_job_hit=r2 == tr2 and c2 == tc2,
            delta2_hint_hit=delta2 == td2,
            delta2_hint_rank=0 if delta2 == td2 else None,
            c1_order_hit=c1 == tc1,
            c1_order_rank=0 if c1 == tc1 else None,
            full_slot_hit=hit,
        )
    return simulate_one(p.number, k, tier=tier, max_delta2=max_delta2, r2_pct=r2_pct)


def run_empirical_subprocess(
    suite: Sequence[PuzzleTarget],
    *,
    tier: str = "focus",
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
    r2_pct: float | None = None,
) -> list[EmpiricalRecord]:
    """Run blind hunt simulation on every puzzle in ``suite``."""
    if max_delta2 < 1:
        raise ValueError("max_delta2 must be >= 1")
    records: list[EmpiricalRecord] = []
    for p in suite:
        t0 = time.perf_counter()
        result = _simulate(p, tier=tier, max_delta2=max_delta2, r2_pct=r2_pct)
        elapsed = time.perf_counter() - t0
        records.append(
            EmpiricalRecord(
                n=result.n,
                tier=tier,
                success=result.full_slot_hit,
                r2_job_hit=result.r2_job_hit,
                delta2_hint_hit=result.delta2_hint_hit,
                c1_order_hit=result.c1_order_hit,
                elapsed=elapsed,
            )
        )
    return records


def build_test_suite(
    *,
    min_n: int,
    max_n: int,
    suite_window: int = 3,
    recent_ns: Sequence[int] | None = None,
) -> list[PuzzleTarget]:
    """Build a rolling window of recent high-N puzzles for the empirical batch."""
    all_puzzles = _puzzle_suite(min_n=min_n, max_n=max_n)
    if not all_puzzles:
        return []
    if recent_ns:
        by_n = {p.number: p for p in all_puzzles}
        return [by_n[n] for n in recent_ns if n in by_n]
    return all_puzzles[-max(1, suite_window) :]


def success_rate(records: Sequence[EmpiricalRecord]) -> float:
    if not records:
        return 0.0
    return sum(1 for r in records if r.success) / len(records)
