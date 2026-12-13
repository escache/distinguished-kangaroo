"""Tests for revelation method discovery."""

from __future__ import annotations

from kangaroo_solver.revelation_discovery import CATALOG, PROBE_MAP, run_discovery


def test_catalog_non_empty():
    assert len(CATALOG) >= 10


def test_all_probes_run():
    report = run_discovery()
    assert report["probes_run"] == len(PROBE_MAP)
    assert report["corpus_size"] >= 82
    assert len(report["results"]) == len(PROBE_MAP)
    assert len(report["ranked"]) == len(PROBE_MAP)


def test_each_probe_returns_metrics():
    report = run_discovery()
    for row in report["results"]:
        assert "method_id" in row
        assert "signal_score" in row
        assert "detail" in row
