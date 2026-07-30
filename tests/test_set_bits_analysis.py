"""Tests for set-bit / Hamming analysis."""

from __future__ import annotations

from kangaroo_solver.ctheory import TRAILING_138, decompose_full
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.set_bits import (
    cli_fingerprint,
    fingerprint_clusters,
    hamming_int,
    loo_cli_fingerprint,
    run_audit,
    summarize_popcount,
)


def test_hamming_identical_zero():
    assert hamming_int(0xABC, 0xABC) == 0


def test_cli_fingerprint_unique_full_corpus():
    cl = fingerprint_clusters(min_n=1)
    assert cl["keys"] == 83
    assert cl["unique_fingerprints"] == 83


def test_cli_fingerprint_unique_on_high_n():
    cl = fingerprint_clusters(min_n=67)
    assert cl["keys"] >= 16
    assert cl["unique_fingerprints"] == cl["keys"]


def test_popcount_not_all_equal_n():
    pop = summarize_popcount(min_n=1)
    assert pop["count"] == 83
    assert pop["pop_k_max"] < 130  # not all keys have all bits set


def test_trailing_not_equal_any_solved_key():
    for p in load_puzzles():
        if p.private_key:
            assert int(p.private_key, 16) != TRAILING_138


def test_run_audit_verdicts():
    data = run_audit(min_n=67)
    assert data["popcount_all"]["count"] == 83
    assert data["verdicts"]["cli_fingerprint_unique"] is True
    assert data["loo_cli_fingerprint"]["hits"] == 0


def test_cli_fingerprint_fields():
    p = next(p for p in load_puzzles() if p.private_key and p.number == 130)
    k = int(p.private_key, 16)
    fp = cli_fingerprint(k, 130)
    d = decompose_full(k)
    assert fp.pop_d1 == d.d1.bit_count()
    assert fp.mask_lo16 == d.d1 & 0xFFFF
