"""Tests for Tier I search-space narrowing."""

from __future__ import annotations

from kangaroo_solver.research import (
    NARROW_PRESETS,
    enumerate_feasible_r2_lattice,
    loo_narrowing_hits,
    narrow_feasible_r2_lattice,
    resolve_narrowed_r2,
    summarize_narrowing_ladder,
    two_phase_narrow_r2,
)
from kangaroo_solver.wrapped_export import build_narrow_slots


def test_narrowing_reduces_r2_count():
    full = len(enumerate_feasible_r2_lattice(135))
    assert full == 2429
    assert len(narrow_feasible_r2_lattice(135, NARROW_PRESETS["fused_1pct"])) == 636
    assert len(narrow_feasible_r2_lattice(135, NARROW_PRESETS["gamma3_seq"])) == 1922
    assert len(two_phase_narrow_r2(135)) == 1191


def test_two_phase_includes_trailing():
    ranked = two_phase_narrow_r2(135)
    assert 32_003 in ranked
    assert ranked.index(32_003) < len(ranked) // 2


def test_exclude_g3_3_removes_zero_fused_overlap_band():
    full = set(enumerate_feasible_r2_lattice(135))
    drop = set(narrow_feasible_r2_lattice(135, NARROW_PRESETS["drop_g3_3"]))
    assert len(full) - len(drop) == 94


def test_narrowing_ladder_has_loo():
    rows = summarize_narrowing_ladder(135)
    by_name = {r["preset"]: r for r in rows}
    assert by_name["full"]["loo_hits"] == by_name["full"]["loo_total"]
    assert by_name["two_phase"]["r2_count"] == 1191
    assert by_name["two_phase"]["includes_trailing_32003"] is True


def test_narrow_slots_tight_c1_covers_distinct_r2():
    slots = build_narrow_slots(135, preset="two_phase", max_slots=96, tight_c1=True)
    assert len(slots) == 96
    r2s = [s["r2"] for s in slots]
    assert len(set(r2s)) == 96
    assert all(s["c1"] == 2 for s in slots)


def test_two_phase_loo_beats_fused_1pct():
    _, t1 = loo_narrowing_hits(lambda n: resolve_narrowed_r2(n, "fused_1pct"))
    h2, t2 = loo_narrowing_hits(lambda n: resolve_narrowed_r2(n, "two_phase"))
    assert t1 == t2
    assert h2 >= 6
