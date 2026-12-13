"""Backtest CSP variable orderings and prune rates on solved keys."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from ..ctheory import decompose_level1, decompose_level2, decompose_level3
from ..puzzle_db import load_puzzles
from ..research import DEFAULT_DELTA2_HINTS_MAX, strategic_delta2_hints
from .graph import VariableName, build_ctheory_csp_graph
from .solver import CSPConfig, CSPSolver, SlotAssignment


@dataclass(frozen=True)
class OrderingSpec:
    name: str
    order: tuple[VariableName, ...]
    description: str


def ordering_catalog() -> tuple[OrderingSpec, ...]:
    return (
        OrderingSpec(
            "phase_default",
            ("gamma3", "r2", "c2", "delta2", "c1"),
            "γ₃ band → R₂ → C₂ → Δ₂ hints → C₁ (mirrors Tier I ladder)",
        ),
        OrderingSpec(
            "r2_first",
            ("r2", "c2", "delta2", "c1", "gamma3"),
            "R₂ lattice first; γ₃ checked late (legacy job-builder shape)",
        ),
        OrderingSpec(
            "c2_first",
            ("c2", "gamma3", "r2", "delta2", "c1"),
            "C₂ carry before lattice (tests C₂-led pruning)",
        ),
        OrderingSpec(
            "delta2_first",
            ("delta2", "r2", "c2", "c1", "gamma3"),
            "Δ₂ hints first — stress-test infeasible early branches",
        ),
        OrderingSpec(
            "c1_first",
            ("c1", "r2", "c2", "delta2", "gamma3"),
            "C₁ order before decomposition (expected high prune)",
        ),
    )


def _true_assignment(n: int, k: int) -> SlotAssignment:
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    _, g3, _ = decompose_level3(r2)
    return SlotAssignment(gamma3=g3, r2=r2, c2=c2, delta2=delta2, c1=c1)


def _hint_rank(n: int, slot: SlotAssignment, k_lo: int, k_hi: int) -> int | None:
    hints = strategic_delta2_hints(slot.r2, slot.c2, k_lo, k_hi, n)
    try:
        return hints.index(slot.delta2)
    except ValueError:
        return None


def backtest_variable_orderings(
    *,
    min_n: int = 75,
    narrowing: str = "two_phase",
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
    orderings: tuple[OrderingSpec, ...] | None = None,
) -> dict[str, Any]:
    """
    For each solved key and variable ordering, measure:
      - whether the true slot is reachable
      - emission rank under CSP search
      - prune rate and per-constraint prune counts (on puzzle #135 template)
    """
    specs = orderings or ordering_catalog()
    per_key: list[dict[str, Any]] = []
    summary: dict[str, dict[str, Any]] = {}

    for spec in specs:
        summary[spec.name] = {
            "description": spec.description,
            "order": list(spec.order),
            "found": 0,
            "hint_capped": 0,
            "total": 0,
            "prune_rate_135": None,
            "assignments_emitted_135": None,
        }

    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        target = _true_assignment(p.number, k)
        hint_rank = _hint_rank(p.number, target, p.range_min, p.range_max)

        row: dict[str, Any] = {
            "n": p.number,
            "target": asdict(target),
            "delta2_hint_rank": hint_rank,
            "delta2_hint_hit": hint_rank is not None and hint_rank < max_delta2,
            "orderings": {},
        }

        for spec in specs:
            cfg = CSPConfig(
                puzzle=p.number,
                narrowing=narrowing,
                max_delta2=max_delta2,
                variable_order=spec.order,
            )
            solver = CSPSolver(cfg)
            found, rank, stats = solver.find_target(target)
            row["orderings"][spec.name] = {
                "found": found,
                "rank": rank,
                "prune_rate": round(stats.prune_rate, 4),
                "nodes_visited": stats.nodes_visited,
            }
            summary[spec.name]["total"] += 1
            if found:
                summary[spec.name]["found"] += 1
            if hint_rank is not None and hint_rank < max_delta2:
                summary[spec.name]["hint_capped"] += 1

        per_key.append(row)

    # Prune profile at N=135 (representative scale)
    for spec in specs:
        cfg = CSPConfig(
            puzzle=135,
            narrowing=narrowing,
            max_delta2=max_delta2,
            max_slots=96,
            variable_order=spec.order,
        )
        _, stats = CSPSolver(cfg).enumerate_slots()
        summary[spec.name]["prune_rate_135"] = round(stats.prune_rate, 4)
        summary[spec.name]["assignments_emitted_135"] = stats.assignments_emitted
        summary[spec.name]["prune_by_constraint_135"] = stats.prune_by_constraint
        summary[spec.name]["domain_sizes_135"] = stats.domain_sizes

    graph = build_ctheory_csp_graph(135)
    return {
        "min_n": min_n,
        "narrowing": narrowing,
        "max_delta2": max_delta2,
        "graph": graph.as_dict(),
        "ordering_summary": summary,
        "per_key": per_key,
    }
