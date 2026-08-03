"""Tests for UniMath-inspired corpora verification."""

from __future__ import annotations

from kangaroo_solver.unimath_corpora import CHECKS, corpus, run_all
from kangaroo_solver.unimath_insights import INSIGHT_CHECKS, run_insights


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


def test_all_insight_checks_run():
    keys = corpus()
    insights = run_insights(keys)
    assert len(insights) == len(INSIGHT_CHECKS)
    for ins in insights:
        assert ins.ok
        assert ins.phase in {"A", "B", "C", "D"}
        assert ins.detail


def test_run_all_includes_insights():
    report = run_all()
    assert "insights" in report
    assert len(report["insights"]) == len(INSIGHT_CHECKS)
