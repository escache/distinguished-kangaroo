"""Tests for CSP hunt solver and ordering backtest."""

from __future__ import annotations

from kangaroo_solver.csp import (
    CSPConfig,
    CSPSolver,
    backtest_variable_orderings,
    build_ctheory_csp_graph,
    build_hunt_jobs_csp,
)
from kangaroo_solver.ctheory import decompose_level1, decompose_level2, decompose_level3
from kangaroo_solver.puzzle_db import load_puzzles


def test_csp_graph_exports():
    g = build_ctheory_csp_graph(135)
    d = g.as_dict()
    assert d["puzzle"] == 135
    assert len(d["variables"]) == 6
    assert any(c["id"] == "gamma3_filter" for c in d["constraints"])


def test_solver_finds_known_slot_135():
    k = 0x6D9392A16883F90903D5F78DA57AF07EB2
    r1, c1, _ = decompose_level1(k)
    r2, c2, d2 = decompose_level2(r1)
    _, g3, _ = decompose_level3(r2)

    solver = CSPSolver(CSPConfig(puzzle=135, narrowing="two_phase", max_slots=200))
    from kangaroo_solver.csp.solver import SlotAssignment

    target = SlotAssignment(gamma3=g3, r2=r2, c2=c2, delta2=d2, c1=c1)
    found, rank, stats = solver.find_target(target)
    assert found
    assert rank is not None and rank >= 1
    assert stats.prune_rate >= 0


def test_dynamic_constraint_injection():
    from kangaroo_solver.csp.solver import SlotAssignment

    k = 0x6D9392A16883F90903D5F78DA57AF07EB2
    r1, c1, _ = decompose_level1(k)
    r2, c2, d2 = decompose_level2(r1)
    _, g3, _ = decompose_level3(r2)
    target = SlotAssignment(gamma3=g3, r2=r2, c2=c2, delta2=d2, c1=c1)

    solver = CSPSolver(CSPConfig(puzzle=135, narrowing="two_phase"))

    def block_r2(a):
        return a.get("r2") != 32_207

    solver.add_constraint("block_r2", block_r2)
    found, _, stats = solver.find_target(target)
    assert not found
    assert stats.branches_pruned > 0


def test_build_hunt_jobs_csp_shape():
    jobs, stats = build_hunt_jobs_csp(
        CSPConfig(puzzle=135, narrowing="two_phase", max_slots=32),
    )
    assert len(jobs) <= 32
    assert len(jobs) >= 1
    assert len(jobs[0]) == 4  # prio, r2, c2, label
    assert 0 <= stats.prune_rate <= 1


def test_ordering_backtest_runs():
    report = backtest_variable_orderings(min_n=130, narrowing="two_phase")
    assert report["ordering_summary"]["phase_default"]["total"] >= 2
    assert "graph" in report
    for row in report["per_key"]:
        assert "orderings" in row


def test_phase_default_beats_c1_first_on_recall():
    report = backtest_variable_orderings(min_n=105, narrowing="two_phase")
    s = report["ordering_summary"]
    assert s["phase_default"]["found"] >= s["c1_first"]["found"]
