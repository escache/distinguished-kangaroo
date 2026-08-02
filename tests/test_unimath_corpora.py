"""Tests for UniMath-inspired corpora verification."""

from __future__ import annotations

from kangaroo_solver.unimath_corpora import CHECKS, corpus, run_all


def test_corpus_non_empty():
    keys = corpus()
    assert len(keys) >= 82


def test_all_unimath_checks_pass_on_corpus():
    report = run_all()
    assert report["corpus_size"] >= 82
    assert report["all_ok"], report["theorems"]


def test_each_check_runs():
    keys = corpus()
    for fn in CHECKS:
        result = fn(keys)
        assert result.total > 0, fn.__name__
        assert result.ok, f"{fn.__name__}: {result.passed}/{result.total} — {result.detail}"
