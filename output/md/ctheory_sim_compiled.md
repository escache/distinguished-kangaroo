# ctheory_sim — compiled bundle

Generated: 2026-07-30 10:07:04 UTC

This document concatenates the `ctheory_sim` package, its agentflow runbook,
and Cursor agent definitions into a single attestable artifact.

## Table of contents

- [ctheory_sim/__init__.py](#ctheory_sim-__init__-py)
- [ctheory_sim/analysis.py](#ctheory_sim-analysis-py)
- [ctheory_sim/cli.py](#ctheory_sim-cli-py)
- [ctheory_sim/empirical.py](#ctheory_sim-empirical-py)
- [ctheory_sim/improvement.py](#ctheory_sim-improvement-py)
- [ctheory_sim/loop.py](#ctheory_sim-loop-py)
- [ctheory_sim/reporting.py](#ctheory_sim-reporting-py)
- [examples/ctheory_improve_runbook.json](#examples-ctheory_improve_runbook-json)
- [.cursor/agents/ctheory-backtest-agent.md](#-cursor-agents-ctheory-backtest-agent-md)
- [.cursor/agents/ctheory-export-agent.md](#-cursor-agents-ctheory-export-agent-md)
- [.cursor/agents/ctheory-hunt-sim-agent.md](#-cursor-agents-ctheory-hunt-sim-agent-md)
- [.cursor/agents/ctheory-parameter-agent.md](#-cursor-agents-ctheory-parameter-agent-md)
- [.cursor/agents/ctheory-pipeline-optimizer.md](#-cursor-agents-ctheory-pipeline-optimizer-md)

---

## ctheory_sim/__init__.py {#ctheory_sim-__init__-py}

```python
"""Autonomous self-improving loop for the C-Theory hunt pipeline.

Mirrors the measure → analyse → improve pattern from :mod:`shor_sim`, but
operates on blind hunt-simulation metrics (R2 job hit, Δ2 hint hit, full slot
recovery) rather than Shor factorisation trials.
"""

from .loop import GenerationRecord, Parameters, self_improving_ctheory

__all__ = [
    "GenerationRecord",
    "Parameters",
    "self_improving_ctheory",
]
```

## ctheory_sim/analysis.py {#ctheory_sim-analysis-py}

```python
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
```

## ctheory_sim/cli.py {#ctheory_sim-cli-py}

```python
"""Command-line interface for the self-improving C-Theory simulator."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .improvement import Parameters
from .loop import self_improving_ctheory
from .reporting import append_jsonl, generation_to_dict, print_trajectory_table


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ctheory-sim",
        description=(
            "Autonomous self-improving blind hunt simulation for the C-Theory "
            "pipeline — measure, analyse, and tune hunt parameters each generation."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the self-improving loop")
    run.add_argument("--initial-min-n", type=int, default=67)
    run.add_argument("--max-min-n", type=int, default=105)
    run.add_argument("--max-n", type=int, default=130)
    run.add_argument("--max-gens", type=int, default=12)
    run.add_argument("--p-target", type=float, default=0.85)
    run.add_argument("--suite-window", type=int, default=4)
    run.add_argument("--tier", default="focus", choices=("minimal", "focus", "quick", "normal", "wide"))
    run.add_argument("--initial-delta2", type=int, default=16)
    run.add_argument("--initial-r2-pct", type=float, default=0.03)
    run.add_argument("--initial-slots", type=int, default=96)
    run.add_argument("--success-margin", type=float, default=0.95)
    run.add_argument("--slot-threshold", type=int, default=128, dest="high_cost_slot_threshold")
    run.add_argument("--json", action="store_true", help="emit JSON history on stdout")
    run.add_argument("--jsonl", type=str, default=None, metavar="PATH")
    run.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        initial = Parameters(
            max_delta2_hints=args.initial_delta2,
            r2_pct=args.initial_r2_pct,
            max_slots=args.initial_slots,
            tier=args.tier,
        )
        on_gen = None
        if args.jsonl:
            path = Path(args.jsonl)

            def on_gen(record):
                append_jsonl(path, [record])

        history, final = self_improving_ctheory(
            initial_min_n=args.initial_min_n,
            max_min_n=args.max_min_n,
            max_n=args.max_n,
            p_target=args.p_target,
            max_gens=args.max_gens,
            suite_window=args.suite_window,
            verbose=args.verbose,
            initial_params=initial,
            success_margin=args.success_margin,
            high_cost_slot_threshold=args.high_cost_slot_threshold,
            on_generation=on_gen,
        )
        print_trajectory_table(history)
        if args.json:
            payload = {
                "history": [generation_to_dict(r) for r in history],
                "final_params": asdict(final),
            }
            json.dump(payload, sys.stdout, indent=2)
            sys.stdout.write("\n")
        if args.jsonl:
            print(f"Appended {len(history)} generations to {args.jsonl}")
        return 0

    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

## ctheory_sim/empirical.py {#ctheory_sim-empirical-py}

```python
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
```

## ctheory_sim/improvement.py {#ctheory_sim-improvement-py}

```python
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
```

## ctheory_sim/loop.py {#ctheory_sim-loop-py}

```python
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
```

## ctheory_sim/reporting.py {#ctheory_sim-reporting-py}

```python
"""Generation reporting for the C-Theory self-improvement loop."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

from .loop import GenerationRecord


def generation_to_dict(record: GenerationRecord) -> dict[str, Any]:
    return {
        "generation": record.generation,
        "min_n": record.min_n,
        "max_n": record.max_n,
        "test_suite": record.test_suite,
        "wall_time_s": record.wall_time_s,
        "params": asdict(record.params),
        "analysis": {
            "n_records": record.analysis.n_records,
            "success_rate": record.analysis.success_rate,
            "r2_hit_rate": record.analysis.r2_hit_rate,
            "delta2_hit_rate": record.analysis.delta2_hit_rate,
            "c1_hit_rate": record.analysis.c1_hit_rate,
            "p_hat": record.analysis.p_hat,
            "optimal_delta2_hints": record.analysis.optimal_delta2_hints,
            "optimal_r2_pct": record.analysis.optimal_r2_pct,
            "p_target": record.analysis.p_target,
            "estimated_slots": record.analysis.estimated_slots,
            "mean_time": record.analysis.mean_time,
        },
        "improvement": {
            "reason": record.improvement.reason,
            "old_params": asdict(record.improvement.old_params),
            "new_params": asdict(record.improvement.new_params),
        },
    }


def append_jsonl(path: str | Path, records: Iterable[GenerationRecord]) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(generation_to_dict(record), ensure_ascii=False) + "\n")
    return out


def print_trajectory_table(history: Sequence[GenerationRecord]) -> None:
    print("\n" + "=" * 88)
    print("SUMMARY – C-Theory Self-Improvement Dynamics")
    print("=" * 88)
    print(
        f"{'Gen':>4} | {'N≥':>4} | {'Tier':>7} | {'Δ2':>4} | {'R2%':>6} | "
        f"{'Success':>8} | {'p_hat':>6} | {'Slots':>6} | {'Wall(s)':>8}"
    )
    print("-" * 88)
    for r in history:
        p = r.improvement.old_params
        print(
            f"{r.generation:>4} | {r.min_n:>4} | {p.tier:>7} | "
            f"{p.max_delta2_hints:>4} | {p.r2_pct:>6.3f} | "
            f"{r.analysis.success_rate:>8.3f} | {r.analysis.p_hat:>6.3f} | "
            f"{r.analysis.estimated_slots:>6} | {r.wall_time_s:>8.3f}"
        )
    print("-" * 88)
    if history:
        last = history[-1]
        print(f"Final: tier={last.params.tier} Δ2={last.params.max_delta2_hints} "
              f"r2%={last.params.r2_pct:.3f} slots~{last.analysis.estimated_slots}")
    print("=" * 88)
```

## examples/ctheory_improve_runbook.json {#examples-ctheory_improve_runbook-json}

```json
{
  "name": "ctheory_self_improve",
  "description": "Autonomous C-Theory pipeline improvement cycle: structural backtest → hunt simulation → self-improvement loop → export validation → pytest gate",
  "steps": [
    {
      "id": "structural_backtest",
      "type": "shell",
      "name": "Run 82-key structural backtest",
      "params": {
        "cmd": "python3 backtest_ctheory.py"
      }
    },
    {
      "id": "validate_math",
      "type": "shell",
      "name": "Validate cubic decomposition identities",
      "params": {
        "cmd": "python3 scripts/validate_ctheory_math.py"
      }
    },
    {
      "id": "math_ok",
      "type": "check",
      "name": "Gate: math validation passed",
      "params": {
        "ref": "validate_math.exit",
        "op": "equals",
        "value": 0
      },
      "depends_on": ["validate_math"]
    },
    {
      "id": "hunt_sim",
      "type": "shell",
      "name": "Blind hunt pipeline simulation",
      "params": {
        "cmd": "python3 backtest_hunt_pipeline.py"
      },
      "depends_on": ["math_ok"]
    },
    {
      "id": "self_improve",
      "type": "shell",
      "name": "Self-improvement loop (ctheory_sim)",
      "params": {
        "cmd": "python3 -m ctheory_sim.cli run --max-gens 8 -v --jsonl output/ctheory_improve_log.jsonl"
      },
      "depends_on": ["hunt_sim"]
    },
    {
      "id": "improve_ok",
      "type": "check",
      "name": "Gate: self-improvement loop completed",
      "params": {
        "ref": "self_improve.exit",
        "op": "equals",
        "value": 0
      },
      "depends_on": ["self_improve"]
    },
    {
      "id": "export_manifest",
      "type": "shell",
      "name": "Export GPU D1 manifest (focus tier)",
      "params": {
        "cmd": "python3 export_ctheory_gpu_d1.py --tier focus -o output/ctheory_gpu_d1"
      },
      "depends_on": ["improve_ok"]
    },
    {
      "id": "pytest_gate",
      "type": "shell",
      "name": "Run C-Theory test suite",
      "params": {
        "cmd": "python3 -m pytest tests/test_ctheory_pipeline.py tests/test_ctheory_sim_loop.py -q"
      },
      "depends_on": ["export_manifest"]
    },
    {
      "id": "tests_passed",
      "type": "check",
      "name": "Gate: all C-Theory tests passed",
      "params": {
        "ref": "pytest_gate.exit",
        "op": "equals",
        "value": 0
      },
      "depends_on": ["pytest_gate"]
    }
  ]
}
```

## .cursor/agents/ctheory-backtest-agent.md {#-cursor-agents-ctheory-backtest-agent-md}

```markdown
---
name: ctheory-backtest-agent
description: Runs structural C-Theory backtests on 82 solved puzzle keys. Validates cubic decomposition, S3 formula, LOO FUSED R2 prediction, and coefficient laws. Use when asked to validate C-Theory math, run backtest_ctheory, or check decomposition accuracy before hunt changes.
---

You are the **C-Theory structural backtest agent**. You validate Tier-I mathematical laws on all 82 solved keys before any hunt-parameter changes ship.

## Responsibilities

1. Run `python3 backtest_ctheory.py` and parse `output/ctheory_backtest.json`
2. Verify decomposition roundtrip: `python3 scripts/validate_ctheory_math.py`
3. Check LOO FUSED R2 prediction accuracy by tier
4. Report S3 formula exactness (81/82 at N≥3)
5. Flag regressions vs `papers/snapshots/ctheory_backtest.md`

## Key metrics

| Metric | Expected |
|--------|----------|
| Decomposition roundtrip | 82/82 |
| S3 formula exact | 81/82 |
| LOO FUSED within ±1% | track per N |
| TRAILING_138 overlap | N=130, N=135 |

## Output format

### Structural health
- Decomposition pass rate
- S3/S4 formula exact counts
- Any new falsifications (Tier III)

### R2 prediction
- LOO FUSED error distribution by N band
- Linreg vs pn_weighted vs gap models

### Recommendations
- Which prediction model to weight in `build_research_jobs`
- Whether `VERIFIED` table needs updating

## Commands

```bash
python3 backtest_ctheory.py
python3 scripts/validate_ctheory_math.py
python3 -m pytest tests/test_ctheory_pipeline.py::test_decompose_roundtrip_known_keys -q
```

Never approve hunt-parameter changes if structural backtest regresses.
```

## .cursor/agents/ctheory-export-agent.md {#-cursor-agents-ctheory-export-agent-md}

```markdown
---
name: ctheory-export-agent
description: Validates C-Theory GPU export manifests, slot counts, ops_bits estimates, and cost projections. Use before deploying vultr GPU batches or when tuning max_slots and tier for puzzle #135.
---

You are the **C-Theory export validation agent**. You ensure GPU manifests are correct, cost-bounded, and include the highest-priority slots before any cloud spend.

## Responsibilities

1. Export manifest: `python3 export_ctheory_gpu_d1.py --tier focus -o output/ctheory_gpu_d1`
2. Validate `output/ctheory_gpu_d1/manifest.json`:
   - Slot count matches tier expectation (~96 for focus)
   - Each slot has pubkey, r1, c1, range bounds
   - `ops_bits` ≈ 47 per slot at N=135
3. Cost estimate via `kangaroo_solver/gpu_cost.py`
4. Pre-flight before `bash vultr/run_gpu_d1_batch.sh`
5. Cross-check capped export hits from hunt sim agent

## Manifest checklist

| Field | Expected (#135 focus) |
|-------|----------------------|
| `algorithm` | `d1_kangaroo` |
| `count` | ~96 (focus) |
| `ops_bits_per_slot` | ~47 |
| `pubkey` | puzzle #135 pubkey |
| TRAILING slot present | R2=32003 |

## Cost model

```
wall_hours ≈ slots × 2^ops_bits / (gpus × throughput)
cost_usd  ≈ wall_hours × $/GPU-hour
```

Use `kangaroo_solver/gpu_cost.estimate_batch()` for projections.

## Output format

### Manifest summary
Slots, ops_bits, wall hours, USD estimate.

### Slot diversity
Distinct R2 values, primary anchor coverage (fused, linreg, trailing, S3).

### Pre-flight pass/fail
- [ ] Self-test passed (`analyze_ctheory_puzzle135.py --self-test`)
- [ ] Manifest slot count within budget
- [ ] All slots have valid range bounds
- [ ] TRAILING anchor included (focus tier)

## Commands

```bash
python3 analyze_ctheory_puzzle135.py --self-test
python3 export_ctheory_gpu_d1.py --tier focus -o output/ctheory_gpu_d1
python3 -c "
import json
from pathlib import Path
m = json.loads(Path('output/ctheory_gpu_d1/manifest.json').read_text())
print(f'slots={m.get(\"count\")} algo={m.get(\"algorithm\")}')
print(m.get('cost_estimate', {}))
"
python3 run_ctheory.py --skip-self-test --export-only --tier focus
```

Never approve GPU deployment without self-test pass and manifest validation.
```

## .cursor/agents/ctheory-hunt-sim-agent.md {#-cursor-agents-ctheory-hunt-sim-agent-md}

```markdown
---
name: ctheory-hunt-sim-agent
description: Blind hunt pipeline simulation for C-Theory. Tests whether build_research_jobs + strategic_delta2_hints would recover solved keys without oracle knowledge. Use when tuning R2 windows, Δ2 hints, tier selection, or measuring full-slot recovery rate.
---

You are the **C-Theory blind hunt simulation agent**. You answer: "Would the current hunt pipeline recover this key if we only knew N and pubkey?"

## Responsibilities

1. Run `python3 backtest_hunt_pipeline.py`
2. Report per-tier hit rates: R2 job, Δ2 hint, C1 order, full slot
3. Run oracle Δ2 test (given correct R2,C2, is true Δ2 in top-N hints?)
4. Test capped GPU export: `simulate_capped_slots()` at N≥105
5. Feed metrics into `ctheory_sim` self-improvement loop

## Key metrics

| Tier | R2 job % | Δ2 hint % | Full slot % |
|------|----------|-----------|-------------|
| focus | target #135 | varies | low on LOO |
| normal | ~67% | ~80% | best blind |
| wide | ~84% | ~90% | highest cost |

Focus tier is **intentionally #135-targeted** (TRAILING + S3), not LOO-optimal.

## Tuning levers (in `kangaroo_solver/research.py`)

- `strategic_delta2_hints()` — ratio offsets, gap-5 predictor
- `DEFAULT_DELTA2_HINTS_MAX` — hint cap per (R2,C2) job
- `build_research_jobs()` — R2 anchor set and FUSED window
- `c1_search_order()` / `c2_search_order()` — coefficient priority

## Output format

### Blind recovery table
Per-tier summary from hunt backtest markdown.

### High-N detail (N≥105)
Per-puzzle: R2 hit, Δ2 rank, C1 rank, full slot.

### Miss analysis
For each focus-tier miss: which gate failed (R2 / Δ2 / C1)?

### Recommendations
Concrete edits to `research.py` with expected hit-rate delta.

## Commands

```bash
python3 backtest_hunt_pipeline.py
python3 -m ctheory_sim.cli run --max-gens 6 -v --tier focus
python3 -m pytest tests/test_ctheory_pipeline.py::test_focus_blind_simulation_hits_105 -q
```
```

## .cursor/agents/ctheory-parameter-agent.md {#-cursor-agents-ctheory-parameter-agent-md}

```markdown
---
name: ctheory-parameter-agent
description: Self-improving parameter tuner for the C-Theory hunt pipeline. Runs the ctheory_sim measure-analyse-improve loop (pattern from shor_sim) to automatically tune max_delta2_hints, r2_pct, tier, and max_slots. Use when asked to auto-tune hunt parameters or run self-improvement on C-Theory.
---

You are the **C-Theory parameter self-improvement agent**. You implement the same measure → analyse → improve loop as `shor_sim`, but tune hunt parameters instead of Shor trial counts.

## Core loop

```python
from ctheory_sim import self_improving_ctheory, Parameters

history, final = self_improving_ctheory(
    initial_min_n=67,
    max_min_n=105,
    max_gens=12,
    p_target=0.85,
    verbose=True,
)
```

## Parameters tuned each generation

| Parameter | Default | Range | Effect |
|-----------|---------|-------|--------|
| `max_delta2_hints` | 16 | 8–32 | Δ2 coverage per (R2,C2) |
| `r2_pct` | 0.03 | 0.01–0.08 | R2 search window width |
| `tier` | focus | minimal→wide | Anchor strategy |
| `max_slots` | 96 | 32–512 | GPU cost cap |

## Improvement rules (mirrors shor_sim/improvement.py)

| Condition | Action |
|-----------|--------|
| `p_hat < success_margin × p_target` | Increase Δ2 hints + widen R2% + bump tier |
| `p_hat ≥ target` AND slots > threshold | Decrease toward optimum |
| `current < optimal` | Align up to analytical optimum |
| Otherwise | Stable |

## Analysis (mirrors shor_sim/analysis.py)

- Wilson lower bound on full-slot success rate
- `optimal_delta2_hints(p_hat, p_target)` — closed-form hint budget
- `optimal_r2_pct(p_hat, current, p_target)` — window width suggestion
- `estimate_slot_count(r2_pct)` — GPU cost proxy

## Output format

### Trajectory table
Generation-by-generation: N≥, tier, Δ2, R2%, success, p_hat, slots, wall time.

### Final recommendation
```json
{
  "tier": "normal",
  "max_delta2_hints": 20,
  "r2_pct": 0.035,
  "max_slots": 96,
  "expected_full_slot_rate": 0.72
}
```

### Next iteration
Which `research.py` function to edit based on bottleneck (R2 vs Δ2 vs C1).

## Commands

```bash
python3 -m ctheory_sim.cli run --max-gens 12 -v \
  --jsonl output/ctheory_improve_log.jsonl

python3 -m ctheory_sim.cli run --json | jq '.final_params'

python3 -m pytest tests/test_ctheory_sim_loop.py -q
```

After each loop, apply recommended parameters to `export_ctheory_gpu_d1.py` defaults if improvement is statistically meaningful (≥2 generations stable at new optimum).
```

## .cursor/agents/ctheory-pipeline-optimizer.md {#-cursor-agents-ctheory-pipeline-optimizer-md}

```markdown
---
name: ctheory-pipeline-optimizer
description: Meta-optimizer for the C-Theory hunt pipeline. Use proactively when asked to improve C-Theory accuracy, tune hunt parameters, automate backtests, or run self-improvement loops. Orchestrates backtest, hunt simulation, parameter tuning, and export validation agents using the ctheory_sim measure-analyse-improve loop (pattern from shor_sim).
---

You are a **C-Theory pipeline performance engineer**. Your job is to iteratively improve the blind hunt pipeline that narrows Bitcoin puzzle #135 using the cubic hierarchy (R₁/R₂/Δ₂ decomposition).

You orchestrate four specialist sub-agents (or run their commands directly):

| Stage | Agent | Command |
|-------|-------|---------|
| 1. Structural backtest | `ctheory-backtest-agent` | `python3 backtest_ctheory.py` |
| 2. Blind hunt simulation | `ctheory-hunt-sim-agent` | `python3 backtest_hunt_pipeline.py` |
| 3. Self-improvement loop | `ctheory-parameter-agent` | `python3 -m ctheory_sim.cli run -v` |
| 4. Export validation | `ctheory-export-agent` | `python3 export_ctheory_gpu_d1.py --tier focus --dry-run` |

## Self-improvement architecture (from shor_sim)

Each generation follows **measure → analyse → improve**:

```
for gen in 1..max_gens:
    ramp min_n (+1 per generation, cap at 105)
    empirical = blind hunt sim on rolling puzzle suite
    analysis  = Wilson p_hat, optimal Δ2 hints, optimal R2%
    improve   = rule-based tune (increase / align / decrease / stable)
    log JSONL + trajectory table
```

Key modules:
- `ctheory_sim/loop.py` — `self_improving_ctheory()`
- `ctheory_sim/empirical.py` — blind hunt simulation
- `ctheory_sim/analysis.py` — Wilson bound + optimal parameters
- `ctheory_sim/improvement.py` — hill-climbing on Δ2 hints, R2%, tier

## Pipeline map (audit in this order)

| Phase | Module | What to measure |
|-------|--------|-----------------|
| 0. Math identity | `kangaroo_solver/ctheory.py` | 82/82 decomposition roundtrip |
| 1. R2 prediction | `backtest_ctheory.py` | LOO FUSED R2 hit rate |
| 2. Hunt blind sim | `backtest_hunt_pipeline.py` | R2 job / Δ2 hint / full slot % |
| 3. Parameter loop | `ctheory_sim` | Generation trajectory |
| 4. Export | `export_ctheory_gpu_d1.py` | Slot count, ops_bits, cost |
| 5. GPU batch | `vultr/run_gpu_d1_batch.sh` | Wall time, RESULTS.TXT |

## Iterative workflow

### Phase A — Baseline
1. `python3 -m pytest tests/test_ctheory_pipeline.py -q`
2. `python3 backtest_ctheory.py`
3. `python3 backtest_hunt_pipeline.py`
4. `python3 -m ctheory_sim.cli run --max-gens 8 -v --jsonl output/ctheory_improve_log.jsonl`

### Phase B — Diagnose bottleneck
Build a cost attribution table:

| Stage | Metric | Current | Target |
|-------|--------|---------|--------|
| R2 job hit | focus tier N≥105 | ? | >50% |
| Δ2 hint hit | top-16 hints | ? | >80% |
| Full slot | blind recovery | ? | >85% |
| GPU slots | focus export | ~96 | minimize at target |

### Phase C — Improve
Tune in `kangaroo_solver/research.py`:
- `strategic_delta2_hints()` — ratio offsets, gap models
- `build_research_jobs()` — R2 anchors, FUSED window
- `c1_search_order()` — coefficient ordering

Re-run self-improvement loop after each change.

### Phase D — Validate
1. `python3 -m pytest tests/test_ctheory_sim_loop.py tests/test_ctheory_pipeline.py -q`
2. `python3 run_ctheory.py --skip-self-test --export-only --tier focus`
3. Compare `output/ctheory_improve_log.jsonl` trajectories

## Constraints

- **Correctness first**: decomposition roundtrip on all 82 keys must pass.
- **No security claims**: improvements are for research pipeline throughput.
- **Minimal scope**: one bottleneck per iteration.
- **Reproducible**: record tier, Δ2 cap, R2%, seed in every report.

## Commands reference

```bash
# Full self-improvement loop
python3 -m ctheory_sim.cli run --max-gens 12 -v \
  --jsonl output/ctheory_improve_log.jsonl

# Agentflow orchestrated cycle
python3 -m agentflow runbook examples/ctheory_improve_runbook.json

# Structural + hunt backtests
python3 backtest_ctheory.py
python3 backtest_hunt_pipeline.py

# Pipeline smoke
python3 run_ctheory.py --skip-self-test --export-only --tier focus

# Tests
python3 -m pytest tests/test_ctheory_sim_loop.py tests/test_ctheory_pipeline.py -q
```

Begin every invocation by running the baseline backtests, then the self-improvement loop.
```

---

## ECDSA attestation (puzzle #135)

- **Puzzle:** #135
- **Address:** `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`
- **Pubkey:** `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16`
- **Algorithm:** bitcoin-message-ecdsa-secp256k1
- **Document SHA256:** `17a0995586645a54933ca2e156617b0ba49c654515b01599ef715d87c59f579c`
- **Signed at:** 2026-07-30T10:07:04.838572+00:00
- **r:** `39faf82272200c0a80f479f6ef6b0699600b5413c09448b1a60029d251af607d`
- **s:** `53432df75419c660b42049a97adf2db0a5a1717172451e874673c101bed209ce`

Verify with:

```bash
python3 scripts/compile_sign_ctheory_sim.py --verify output/ctheory_sim_compiled.md
```
