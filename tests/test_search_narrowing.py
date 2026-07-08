"""Tests for Tier I search-space narrowing."""

from __future__ import annotations

from kangaroo_solver.research import (
    NARROW_PRESETS,
    enumerate_feasible_r2_lattice,
    narrow_feasible_r2_lattice,
    summarize_narrowing_ladder,
)
from kangaroo_solver.wrapped_export import build_narrow_slots


def test_narrowing_reduces_r2_count():
    full = len(enumerate_feasible_r2_lattice(135))
    assert full == 2429
    fused_1 = len(narrow_feasible_r2_lattice(135, NARROW_PRESETS["fused_1pct"]))
    assert fused_1 == 626
    assert fused_1 < full
    g12 = len(narrow_feasible_r2_lattice(135, NARROW_PRESETS["gamma3_seq"]))
    assert g12 == 1922


def test_exclude_g3_3_removes_zero_fused_overlap_band():
    full = set(enumerate_feasible_r2_lattice(135))
    drop = set(narrow_feasible_r2_lattice(135, NARROW_PRESETS["drop_g3_3"]))
    assert len(full) - len(drop) == 94


def test_narrowing_ladder_monotonic():
    rows = summarize_narrowing_ladder(135)
    counts = {r["preset"]: r["r2_count"] for r in rows}
    assert counts["full"] == 2429
    assert counts["fused_1pct"] < counts["fused_3pct"] < counts["full"]


def test_narrow_slots_smaller_than_lattice():
    narrow = build_narrow_slots(135, max_slots=96)
    assert len(narrow) <= 96
    assert narrow[0]["r2_label"].startswith("narrow_")
