"""Tests for FUSED-ranked feasible R2 lattice (#135)."""

from __future__ import annotations

from kangaroo_solver.ctheory import fused_r2
from kangaroo_solver.research import (
    enumerate_feasible_r2_lattice,
    fused_ranked_r2_jobs,
    rank_feasible_r2_by_fused,
)
from kangaroo_solver.wrapped_export import build_fused_ranked_slots, build_minimal_slots


def test_feasible_r2_lattice_count():
    lattice = enumerate_feasible_r2_lattice(135)
    assert len(lattice) == 2429
    assert min(lattice) == 30339
    assert max(lattice) == 32767


def test_fused_ranking_order():
    ranked = rank_feasible_r2_by_fused(135)
    assert len(ranked) == 2429
    assert ranked[0]["rank"] == 1
    fused = fused_r2(135)
    assert ranked[0]["r2"] == int(fused) or abs(ranked[0]["r2"] - fused) <= 1
    for i in range(1, len(ranked)):
        a, b = ranked[i - 1], ranked[i]
        assert (a["fused_distance"], a["r2"]) <= (b["fused_distance"], b["r2"])


def test_trailing_not_rank_one():
    ranked = rank_feasible_r2_by_fused(135)
    assert ranked[0]["r2"] != 32_003
    trailing = next(r for r in ranked if r["r2"] == 32_003)
    assert trailing["rank"] > 1


def test_minimal_slot_fused_first():
    slots = build_minimal_slots(135, fused_first=True)
    assert len(slots) == 1
    assert slots[0]["r2_label"].startswith("fused_rank_")
    assert slots[0]["r2"] != 32_003


def test_fused_ranked_jobs_match_lattice():
    jobs = fused_ranked_r2_jobs(135)
    assert len(jobs) == 2429
    assert jobs[0][0] == 0  # lowest priority number = first
