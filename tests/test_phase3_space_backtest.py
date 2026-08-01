"""Tests for phase-3 search space backtest."""

from __future__ import annotations

from backtest_phase3_space import analyze_one, wrapped_ewrap_covers
from kangaroo_solver.ctheory import decompose_level1, reconstruct_k
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles


def test_all_keys_reconstruct_and_bounds():
    for p in load_puzzles():
        if not p.private_key:
            continue
        row = analyze_one(p)
        assert row.reconstruct_ok
        assert row.d1_lt_r1_sq
        assert row.d1_in_puzzle_bounds


def test_wrapped_covers_low_n_with_large_window():
    p = get_puzzle(40)
    k = int(p.private_key, 16)  # type: ignore[arg-type]
    r1, c1, _ = decompose_level1(k)
    hit, _, _ = wrapped_ewrap_covers(k, r1, c1, 500)
    assert hit


def test_high_n_needs_d1_mode_not_wrapped_w7():
    p = get_puzzle(130)
    k = int(p.private_key, 16)  # type: ignore[arg-type]
    r1, c1, d1 = decompose_level1(k)
    assert reconstruct_k(r1, c1, d1) == k
    row = analyze_one(p)
    assert row.phase3_mode_w7 == "d1"
    assert not row.wrapped_covers_w7
    assert row.min_wrapped_window is None
