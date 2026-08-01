"""Tests for C-Theory CSP analysis layer."""

from __future__ import annotations

import json

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.ctheory_csp import (
    CSPAssignment,
    CTheoryCSP,
    build_constraint_graph,
    compare_orderings,
    constraint_d1_ratio,
    constraint_g3_band,
    slot_reachable,
)
from kangaroo_solver.d1_narrowing import narrowed_d1_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles


def test_build_constraint_graph_p135():
    g = build_constraint_graph(135, constraints=["g3_band"])
    assert g["puzzle"] == 135
    assert g["feasible_r2_lattice"] == 2429
    ids = {n["id"] for n in g["nodes"]}
    assert {"R2", "delta2", "D1", "k", "Q", "constraint:g3_band"} <= ids
    assert len(g["edges"]) >= 8


def test_csp_true_slot_reachable_p105():
    p = get_puzzle(105)
    assert p and p.private_key and p.public_key
    k = int(p.private_key, 16)
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    csp = CTheoryCSP.from_puzzle(105, r2_pct=0.05, order_strategy="fixed")
    assert slot_reachable(csp, r2=r2, c2=c2, delta2=delta2, c1=c1)


def test_propagate_r2_prunes_infeasible():
    csp = CTheoryCSP.from_puzzle(135, r2_pct=0.001)
    assert csp.propagate_r2(1) is False
    assert csp.propagate_r2(31341) is True


def test_modular_g3_band_constraint():
    csp = CTheoryCSP.from_puzzle(135, r2_pct=0.05)
    before = len(csp.r2_domain)
    csp.add_constraint("g3_band", constraint_g3_band())
    assert csp.propagate()
    assert len(csp.r2_domain) <= before


def test_d1_ratio_constraint_narrows_leaf():
    p = get_puzzle(120)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)

    full_iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, "full")
    narrow_iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, "high_n_minmax")
    assert narrow_iv.width < full_iv.width

    csp = CTheoryCSP.from_puzzle(120, r2_pct=0.05, d1_preset="high_n_minmax")
    csp.add_constraint("d1_ratio", constraint_d1_ratio("high_n_minmax"))
    asg = CSPAssignment(r2=r2, c2=c2, delta2=delta2, r1=r1, c1=c1)
    slot = csp.yield_slot(asg)
    assert slot is not None
    assert slot.width == narrow_iv.width


def test_mrv_strategy_runs():
    p = next(x for x in load_puzzles() if x.private_key and x.public_key and x.number >= 105)
    k = int(p.private_key, 16)
    csp = CTheoryCSP.from_puzzle(p.number, r2_pct=0.05, order_strategy="mrv")
    slots = list(csp.search(max_slots=10))
    assert len(slots) <= 10
    assert csp.stats.strategy == "mrv"


def test_compare_orderings_smoke():
    data = compare_orderings(min_n=130, strategies=("fixed", "mrv"))
    assert "summary" in data
    assert "fixed" in data["summary"]
    json.dumps(data)  # serializable
