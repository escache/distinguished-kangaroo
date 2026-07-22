"""Tests for anchor tower levels 6–8 and remainder sub-decomposition."""

from __future__ import annotations

from kangaroo_solver.ctheory import (
    ANCHOR_LEVELS,
    decompose_extended,
    decompose_full,
    decompose_level6,
    decompose_level7,
    decompose_level8,
    decompose_remainder,
    reconstruct_remainder,
    s5_from_level6,
    s7_from_level8,
    s_anchor_deterministic,
    verify_anchor_tower,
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


def test_level8_roundtrip():
    for s7 in (1, 2, 3, 27):
        s8, g8, d8 = decompose_level8(s7)
        assert s7_from_level8(s8, g8, d8) == s7
        if s8 > 0:
            assert 0 <= d8 < s8 * s8


def test_anchor_tower_on_solved_keys():
    result = verify_anchor_tower(max_level=8)
    assert result["total"] >= 80
    assert result["exact_by_level"][3] == result["total"] - 1  # N=63 known S3 miss
    for lv in (4, 5, 6, 7, 8):
        assert result["exact_by_level"][lv] == result["total"]
    assert len(result["misses"]) == 1


def test_decompose_extended_roundtrip():
    for p in load_puzzles():
        if not p.private_key or p.number < 105:
            continue
        k = int(p.private_key, 16)
        ext = decompose_extended(k, max_level=8)
        base = decompose_full(k)
        assert ext["k"] == k == base.k
        assert ext["r2"] == base.r2
        for lv in (6, 7, 8):
            assert ext[f"s{lv}"] == s_anchor_deterministic(p.number, lv)


def test_d1_remainder_within_bounds():
    for p in load_puzzles():
        if not p.private_key or p.number < 67:
            continue
        d = decompose_full(int(p.private_key, 16))
        r0, c0, eps = decompose_remainder(d.d1)
        assert reconstruct_remainder(r0, c0, eps) == d.d1
        if r0 > 0:
            assert eps < r0 * r0
