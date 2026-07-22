"""Tests for D1 search-window narrowing."""

from __future__ import annotations

from kangaroo_solver.ctheory import d1_kangaroo_budget
from kangaroo_solver.d1_narrowing import (
    HIGH_N_D1_RATIO_MAX,
    HIGH_N_D1_RATIO_MIN,
    interval_reduction_pct,
    loo_d1_preset,
    narrowed_d1_interval,
    two_phase_d1_intervals,
)
from kangaroo_solver.puzzle_db import get_puzzle


def test_high_n_minmax_reduces_width_by_half():
    target = get_puzzle(135)
    r1 = 2**45  # representative #135-scale R1
    iv = narrowed_d1_interval(r1, 2, target.range_min, target.range_max, "high_n_minmax")
    red = interval_reduction_pct(r1, iv.d1_lo, iv.d1_hi)
    assert red >= 50.0
    assert iv.d1_lo >= 0
    assert iv.d1_hi < r1 * r1


def test_high_n_ratio_constants_match_calibration_tier():
    assert HIGH_N_D1_RATIO_MIN < HIGH_N_D1_RATIO_MAX
    assert HIGH_N_D1_RATIO_MAX - HIGH_N_D1_RATIO_MIN > 0.45


def test_two_phase_union_covers_calibration_loo():
    hits, total = loo_d1_preset("two_phase_high_n", min_n=105, max_n=130)
    assert total == 6
    assert hits == total


def test_high_n_minmax_loo_partial():
    hits, total = loo_d1_preset("high_n_minmax", min_n=105, max_n=130)
    assert total == 6
    assert hits >= 4


def test_narrowed_budget_smaller_than_full():
    r1 = 2**40
    full_steps = d1_kangaroo_budget(r1, for_gpu=True)[2]
    iv = narrowed_d1_interval(r1, 2, 0, r1**3, "high_n_minmax")
    narrow_steps = d1_kangaroo_budget(
        r1, for_gpu=True, d1_lo=iv.d1_lo, d1_hi=iv.d1_hi,
    )[2]
    assert narrow_steps < full_steps


def test_two_phase_intervals_partition():
    r1 = 10_000
    p1, low, high = two_phase_d1_intervals(r1, 1, 0, r1**3)
    assert p1.d1_lo <= p1.d1_hi
    if low:
        assert low.d1_hi < p1.d1_lo
    if high:
        assert high.d1_lo > p1.d1_hi
    total = p1.width + (low.width if low else 0) + (high.width if high else 0)
    assert total == r1 * r1
