"""Tests for level-6 anchors and remainder sub-decomposition."""

from __future__ import annotations

from kangaroo_solver.ctheory import (
    decompose_full,
    decompose_level6,
    decompose_remainder,
    reconstruct_remainder,
    s5_from_level6,
    s6_deterministic,
)
from kangaroo_solver.puzzle_db import load_puzzles


def test_remainder_roundtrip():
    for rem in (0, 1, 42, 172, 469, 10_334_905_252_106):
        r0, c0, eps = decompose_remainder(rem)
        assert reconstruct_remainder(r0, c0, eps) == rem
        if r0 > 0:
            assert 0 <= eps < r0 * r0
            assert 0 <= c0 <= 2


def test_level6_roundtrip():
    for s5 in (1, 2, 3, 27, 81, 243):
        s6, g6, d6 = decompose_level6(s5)
        assert s5_from_level6(s6, g6, d6) == s5
        if s6 > 0:
            assert 0 <= d6 < s6 * s6


def test_level6_anchor_on_solved_keys():
    """S6 formula should match decomposed anchor when S5 > 0."""
    total = exact = 0
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = decompose_full(int(p.private_key, 16))
        total += 1
        s6, _, _ = decompose_level6(d.s5)
        if s6 == s6_deterministic(p.number):
            exact += 1
    assert total >= 80
    assert exact == total


def test_level7_anchor_on_solved_keys():
    from kangaroo_solver.ctheory import decompose_level7, s7_deterministic

    total = exact = 0
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = decompose_full(int(p.private_key, 16))
        s6, _, _ = decompose_level6(d.s5)
        s7, _, _ = decompose_level7(s6)
        total += 1
        if s7 == s7_deterministic(p.number):
            exact += 1
    assert exact == total


def test_d1_remainder_within_bounds():
    for p in load_puzzles():
        if not p.private_key or p.number < 67:
            continue
        d = decompose_full(int(p.private_key, 16))
        r0, c0, eps = decompose_remainder(d.d1)
        assert reconstruct_remainder(r0, c0, eps) == d.d1
        if r0 > 0:
            assert eps < r0 * r0
