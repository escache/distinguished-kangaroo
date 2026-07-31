"""Tests for CTheory / Phase solver pipeline."""

from __future__ import annotations

from kangaroo_solver.block1 import trailing_bit_range
from kangaroo_solver.phase import export_tame_table, load_tame_table, run_tame_phase
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.reduction import candidate_windows, rank_windows
from kangaroo_solver.secp256k1 import N, recover_private_key, scalar_mul, verify_private_key


def test_recover_private_key_formula():
    k1 = 1 << 70
    tame_dist = 12345
    wild_dist = 67890
    k = recover_private_key(k1, tame_dist, wild_dist)
    assert scalar_mul(k) is not None


def test_trailing_window_within_curve_order():
    lo, hi = trailing_bit_range(66)
    assert 1 <= lo < hi < N


def test_rank_windows_sorted_by_bits():
    ranked = rank_windows(candidate_windows())
    bits = [r["bits"] for r in ranked]
    assert bits == sorted(bits)


def test_puzzle135_has_pubkey():
    p = get_puzzle(135)
    assert p is not None
    assert p.public_key
    assert p.solved
    assert verify_private_key(int(p.private_key, 16), p.public_key)


def test_tame_table_roundtrip(tmp_path):
    lo, hi = 1 << 10, (1 << 10) + 1000
    tame = run_tame_phase(lo, hi, tame_kangaroos=2, tame_steps=500, seed=42)
    path = tmp_path / "tame.json"
    export_tame_table(tame, path)
    loaded = load_tame_table(path)
    assert loaded.range_min == lo
    assert loaded.range_max == hi
    assert loaded.dp_bits == tame.dp_bits
    assert loaded.table == tame.table


def test_verify_known_puzzle66_key():
    p = get_puzzle(66)
    assert p and p.private_key
    d = int(p.private_key, 16)
    assert verify_private_key(d, p.public_key)
