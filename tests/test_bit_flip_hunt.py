"""Tests for alternative bit-flip hunt methods."""

from __future__ import annotations

from kangaroo_solver.bit_flip_hunt import (
    METHODS,
    backtest_method,
    bfs_reachable,
    gray,
    gray_reachable,
    inverse_gray,
    trailing_mask_reachable,
)


def test_gray_inverse_roundtrip():
    for i in range(1000):
        assert inverse_gray(gray(i)) == i


def test_backtest_key1_flip_chain():
    """#1->#2->#3 reachable within depth 1 from prev for bfs_prev_key."""
    r = backtest_method("bfs_prev_key", min_n=2, max_n=3, max_depth=1, limit_per_puzzle=10)
    assert 2 in r["hits"]
    assert 3 in r["hits"]


def test_trailing_mask_only_tiny_hits():
    r = backtest_method("trailing_mask", min_n=4, max_n=70, limit_per_puzzle=1000)
    assert len(r["hits"]) < 10  # falsified as general method


def test_bfs_not_universal():
    r = backtest_method("bfs_range_min", min_n=40, max_n=70, max_depth=12)
    hits, total = map(int, r["hit_rate"].split("/"))
    assert hits < total  # not all keys within 12 flips of range_min


def test_methods_catalog():
    assert "gray_range" in METHODS
    assert "bfs_low71" in METHODS


def test_puzzle71_low71_not_at_range_min():
    from kangaroo_solver.puzzle_db import get_puzzle
    from kangaroo_solver.ctheory import TRAILING_138

    low71 = TRAILING_138 & ((1 << 71) - 1)
    p = get_puzzle(71)
    assert p.range_min <= low71 <= p.range_max
    assert not bfs_reachable(p.range_min, low71, max_depth=5)
