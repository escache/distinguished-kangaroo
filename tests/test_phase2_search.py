"""Tests for Phase 2 pubkey-guided Δ2 resolution."""

from __future__ import annotations

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.phase2_search import build_phase2_candidates, first_feasible_delta2, phase2_search_job
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import DEFAULT_DELTA2_HINTS_MAX


def test_build_phase2_candidates_gap5_branch():
    p = get_puzzle(135)
    assert p and p.public_key
    cands = build_phase2_candidates(
        135, 31704, 0,
        pubkey=p.public_key,
        k_lo=p.range_min,
        k_hi=p.range_max,
        max_hints=4,
        d1_pct=0.05,
    )
    assert len(cands) == 4
    assert cands[0].delta2 == 667_393_900
    assert cands[0].c1 == 0  # primary C1 order for N>=130 now leads with 0
    assert cands[0].d1_label.startswith("d1_")
    assert cands[0].d1_width_bits < 90


def test_phase2_candidates_include_true_delta2_for_130():
    p = get_puzzle(130)
    assert p and p.private_key and p.public_key
    k = int(p.private_key, 16)
    r1, _, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    cands = build_phase2_candidates(
        130, r2, c2,
        pubkey=p.public_key,
        k_lo=p.range_min,
        k_hi=p.range_max,
        max_hints=DEFAULT_DELTA2_HINTS_MAX,
    )
    hits = [c for c in cands if c.delta2 == delta2]
    assert hits
    assert hits[0].r1 == r1


def test_phase2_search_job_miss_fast():
    p = get_puzzle(135)
    assert p and p.public_key
    res = phase2_search_job(
        135, 31704, 0,
        pubkey=p.public_key,
        k_lo=p.range_min,
        k_hi=p.range_max,
        max_hints=2,
        full_steps=1000,
        skip_underpowered_d1=False,
    )
    assert res["status"] == "miss"
    assert res["phase2_candidates"] == 2


def test_first_feasible_delta2_matches_hint0_for_135():
    p = get_puzzle(135)
    assert p
    d2 = first_feasible_delta2(31704, 0, p.range_min, p.range_max, n=135)
    assert d2 == 667_393_900
