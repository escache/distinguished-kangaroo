"""Backtracking CSP solver for C-Theory hunt slot enumeration."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from ..ctheory import C1_VALUES, C2_VALUES, G3_VALUES, decompose_level3
from ..d1_narrowing import D1NarrowPreset
from ..phase2 import feasible_delta2_interval
from ..puzzle_db import get_puzzle
from ..research import (
    DEFAULT_DELTA2_HINTS_MAX,
    SearchNarrowing,
    c1_search_order,
    c2_search_order,
    enumerate_feasible_r2_lattice,
    narrow_feasible_r2_lattice,
    resolve_narrowed_r2,
    strategic_delta2_hints,
)
from .constraints import Assignment, ConstraintFn, build_default_constraints
from .graph import VariableName

ConstraintBuilder = Callable[[], ConstraintFn]


@dataclass(frozen=True)
class SlotAssignment:
    gamma3: int
    r2: int
    c2: int
    delta2: int
    c1: int
    d1_phase: int = 1

    def as_tuple(self) -> tuple[int, int, int, int, int]:
        return (self.gamma3, self.r2, self.c2, self.delta2, self.c1)


@dataclass
class SolveStats:
    variable_order: tuple[VariableName, ...]
    nodes_visited: int = 0
    assignments_emitted: int = 0
    branches_pruned: int = 0
    prune_by_constraint: dict[str, int] = field(default_factory=dict)
    domain_sizes: dict[str, int] = field(default_factory=dict)

    @property
    def prune_rate(self) -> float:
        total = self.nodes_visited + self.branches_pruned
        return self.branches_pruned / total if total else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "variable_order": list(self.variable_order),
            "nodes_visited": self.nodes_visited,
            "assignments_emitted": self.assignments_emitted,
            "branches_pruned": self.branches_pruned,
            "prune_rate": round(self.prune_rate, 4),
            "prune_by_constraint": dict(self.prune_by_constraint),
            "domain_sizes": dict(self.domain_sizes),
        }


@dataclass
class CSPConfig:
    puzzle: int = 135
    narrowing: SearchNarrowing | str | None = "drop_g3_3"
    d1_preset: D1NarrowPreset = "two_phase_high_n"
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX
    max_slots: int | None = 96
    variable_order: tuple[VariableName, ...] | None = None
    include_d1_phase: bool = False


class CSPSolver:
    """
    Hunt CSP with dynamic constraint injection.

    Example — add a custom D₁ ratio band without touching phase scripts::

        solver = CSPSolver(CSPConfig(puzzle=135))
        solver.add_constraint("d1_ratio_cap", my_band_fn)
        jobs, stats = solver.build_jobs()
    """

    def __init__(self, config: CSPConfig) -> None:
        self.config = config
        self._extra_constraints: dict[str, ConstraintFn] = {}
        self._extra_builders: dict[str, ConstraintBuilder] = {}

        target = get_puzzle(config.puzzle)
        if target is None:
            raise ValueError(f"puzzle #{config.puzzle} not found")
        self._k_lo = target.range_min
        self._k_hi = target.range_max
        self._n = config.puzzle

        if isinstance(config.narrowing, str):
            self._r2_list = resolve_narrowed_r2(self._n, config.narrowing)
            self._narrowing_obj = None
        elif config.narrowing is not None:
            self._r2_list = narrow_feasible_r2_lattice(self._n, config.narrowing)
            self._narrowing_obj = config.narrowing
        else:
            self._r2_list = enumerate_feasible_r2_lattice(self._n)
            self._narrowing_obj = None

        self._r2_set = frozenset(self._r2_list)
        self._constraints = build_default_constraints(
            self._n,
            self._k_lo,
            self._k_hi,
            narrowing=self._narrowing_obj,
            r2_lattice=self._r2_set,
        )

    def add_constraint(self, name: str, fn: ConstraintFn) -> None:
        """Inject or replace a constraint at runtime."""
        self._extra_constraints[name] = fn

    def register_constraint_builder(self, name: str, builder: ConstraintBuilder) -> None:
        """Register a lazy constraint factory (rebuilt on each solve)."""
        self._extra_builders[name] = builder

    def _active_constraints(self) -> dict[str, ConstraintFn]:
        merged = dict(self._constraints)
        merged.update(self._extra_constraints)
        for name, builder in self._extra_builders.items():
            merged[name] = builder()
        return merged

    def _order(self) -> tuple[VariableName, ...]:
        if self.config.variable_order:
            return self.config.variable_order
        base: tuple[VariableName, ...] = (
            "gamma3",
            "r2",
            "c2",
            "delta2",
            "c1",
        )
        if self.config.include_d1_phase:
            return base + ("d1_phase",)
        return base

    def _domain(self, var: VariableName, partial: Assignment) -> list[Any]:
        if var == "gamma3":
            r2 = partial.get("r2")
            if r2 is not None:
                _, g3, _ = decompose_level3(int(r2))
                return [g3]
            allowed = list(G3_VALUES)
            if self._narrowing_obj and self._narrowing_obj.gamma3_allow is not None:
                allowed = [g for g in allowed if g in self._narrowing_obj.gamma3_allow]
            if self._narrowing_obj and self._narrowing_obj.gamma3_exclude:
                allowed = [g for g in allowed if g not in self._narrowing_obj.gamma3_exclude]
            return allowed

        if var == "r2":
            g3 = partial.get("gamma3")
            out = list(self._r2_list)
            if g3 is not None:
                out = [r for r in out if decompose_level3(r)[1] == g3]
            return out

        if var == "c2":
            return list(c2_search_order(self._n))

        if var == "delta2":
            r2, c2 = partial.get("r2"), partial.get("c2")
            if r2 is None or c2 is None:
                return []
            hints = strategic_delta2_hints(
                int(r2), int(c2), self._k_lo, self._k_hi, self._n,
            )
            capped = list(hints[: self.config.max_delta2])
            iv = feasible_delta2_interval(int(r2), int(c2), self._k_lo, self._k_hi)
            if iv and not capped:
                lo, hi = iv
                capped = [lo, (lo + hi) // 2, hi]
            return capped

        if var == "c1":
            return list(c1_search_order(self._n))

        if var == "d1_phase":
            return [1, 2]

        return []

    def _passes(self, partial: Assignment, constraints: dict[str, ConstraintFn]) -> bool:
        for name, fn in constraints.items():
            if not fn(partial):
                return False
        return True

    def enumerate_slots(
        self,
        *,
        max_slots: int | None = None,
    ) -> tuple[list[SlotAssignment], SolveStats]:
        order = self._order()
        constraints = self._active_constraints()
        stats = SolveStats(variable_order=order)
        cap = max_slots if max_slots is not None else self.config.max_slots
        slots: list[SlotAssignment] = []

        for var in order:
            stats.domain_sizes[var] = len(self._domain(var, {}))

        def _search(idx: int, partial: Assignment) -> None:
            if cap is not None and len(slots) >= cap:
                return
            if idx == len(order):
                stats.nodes_visited += 1
                stats.assignments_emitted += 1
                slots.append(
                    SlotAssignment(
                        gamma3=int(partial["gamma3"]),
                        r2=int(partial["r2"]),
                        c2=int(partial["c2"]),
                        delta2=int(partial["delta2"]),
                        c1=int(partial["c1"]),
                        d1_phase=int(partial.get("d1_phase", 1)),
                    )
                )
                return

            var = order[idx]
            domain = self._domain(var, partial)
            stats.nodes_visited += 1
            any_child = False
            for value in domain:
                child = dict(partial)
                child[var] = value
                if self._passes(child, constraints):
                    any_child = True
                    _search(idx + 1, child)
                    if cap is not None and len(slots) >= cap:
                        return
                else:
                    stats.branches_pruned += 1
                    for name, fn in constraints.items():
                        if not fn(child):
                            stats.prune_by_constraint[name] = (
                                stats.prune_by_constraint.get(name, 0) + 1
                            )
                            break
            if not any_child and domain:
                stats.branches_pruned += 1

        _search(0, {})
        return slots, stats

    def find_target(
        self,
        target: SlotAssignment,
        *,
        max_nodes: int = 500_000,
    ) -> tuple[bool, int | None, SolveStats]:
        """Return whether *target* is found and its emission rank (1-based)."""
        order = self._order()
        constraints = self._active_constraints()
        stats = SolveStats(variable_order=order)
        rank = 0
        found = False

        def _search(idx: int, partial: Assignment) -> bool:
            nonlocal rank, found
            if stats.nodes_visited >= max_nodes:
                return True
            if idx == len(order):
                stats.nodes_visited += 1
                rank += 1
                match = all(
                    partial.get(k) == getattr(target, k)
                    for k in ("gamma3", "r2", "c2", "delta2", "c1")
                )
                if match:
                    found = True
                    stats.assignments_emitted = rank
                    return True
                return False

            var = order[idx]
            domain = self._domain(var, partial)
            stats.nodes_visited += 1
            for value in domain:
                child = dict(partial)
                child[var] = value
                if self._passes(child, constraints):
                    if _search(idx + 1, child):
                        return True
                else:
                    stats.branches_pruned += 1
            return False

        _search(0, {})
        return found, rank if found else None, stats

    def build_jobs(self) -> tuple[list[tuple[int, int, int, str]], SolveStats]:
        """Emit hunt jobs compatible with ``build_research_jobs`` shape."""
        slots, stats = self.enumerate_slots()
        jobs: list[tuple[int, int, int, str]] = []
        seen: set[tuple[int, int]] = set()
        for i, slot in enumerate(slots):
            key = (slot.r2, slot.c2)
            if key in seen:
                continue
            seen.add(key)
            jobs.append((i, slot.r2, slot.c2, f"csp_g{slot.gamma3}"))
        return jobs, stats


def build_hunt_jobs_csp(config: CSPConfig | None = None) -> tuple[list[tuple[int, int, int, str]], SolveStats]:
    """Convenience wrapper for CSP-based job generation."""
    solver = CSPSolver(config or CSPConfig())
    return solver.build_jobs()
