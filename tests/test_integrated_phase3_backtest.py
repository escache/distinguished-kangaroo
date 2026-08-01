"""Tests for integrated Phase-1 R2 + Phase-3 backtest."""

from __future__ import annotations

from backtest_integrated_phase3 import analyze_verified_row, run_backtest
from kangaroo_solver.ctheory import decompose_full, fused_r2, r2_search_window
from kangaroo_solver.puzzle_db import get_puzzle


def test_n67_integrated_row():
    p = get_puzzle(67)
    k = int(p.private_key, 16)  # type: ignore[arg-type]
    row = analyze_verified_row(
        67, k, p.range_min, p.range_max, r2_pct=0.04, window=7
    )
    d = decompose_full(k)
    fused = fused_r2(67)
    _, lo, hi = r2_search_window(67, 0.04)

    assert row.r1_bits == d.r1.bit_length()
    assert row.d1_bits == d.d1.bit_length()
    assert row.bounded_retained_pct == 100.0
    assert row.phase3_mode == "wrapped_CT_possible"
    assert not row.wrapped_w7
    assert row.r2_slots == hi - lo + 1
    assert row.true_r2 == d.r2
    assert row.best_r2 == round(d.r2 / fused, 6)
    # True R2=172 sits just above FUSED+4% window (hi=170 at fused≈164).
    assert not row.true_r2_in_window


def test_run_backtest_eleven_keys():
    data = run_backtest(min_n=67, max_n=120, r2_pct=0.04)
    assert data["count"] == 11
    assert all(r["n"] >= 67 for r in data["rows"])
    assert data["summary"]["true_r2_in_window"] >= 8
