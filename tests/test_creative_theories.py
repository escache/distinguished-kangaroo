"""Tests for creative theory probes."""

from __future__ import annotations

from kangaroo_solver.creative_theories import THEORY_CHECKS, run_creative_theories


def test_creative_theories_run():
    report = run_creative_theories()
    assert report["corpus_size"] >= 82
    assert report["theories_run"] == len(THEORY_CHECKS)
    assert len(report["results"]) == len(THEORY_CHECKS)
