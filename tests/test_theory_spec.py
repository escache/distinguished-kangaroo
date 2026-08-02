"""Tests for the unified theory specification harness."""

from __future__ import annotations

import json
from pathlib import Path

from agentflow.runbook import load_path
from kangaroo_solver.theory_spec.aggregate import aggregate_report
from kangaroo_solver.theory_spec.phases import run_math, run_phases
from kangaroo_solver.theory_spec.report import render_markdown


def test_run_math_passes():
    res = run_math(write=False)
    assert res.ok, res.detail


def test_fast_phases_produce_aggregate(tmp_path):
    results, code = run_phases(
        ("math", "unimath", "revelation", "creative", "aggregate"),
        write=True,
        out_dir=tmp_path,
    )
    assert "aggregate" in results
    assert results["unimath"].ok
    assert (tmp_path / "theory_spec_report.json").is_file() or results["aggregate"].artifacts


def test_aggregate_from_existing_artifacts():
    report = aggregate_report(
        phase_results={"math": {"ok": True, "detail": "test"}},
    )
    assert report["hard_gates"]["validate_math"] is True
    md = render_markdown(report)
    assert "Theory specification harness" in md


def test_theory_spec_runbook_validates():
    path = Path(__file__).resolve().parents[1] / "examples" / "theory_spec_runbook.json"
    rb = load_path(str(path))
    problems = rb.validate()
    assert problems == [], problems


def test_theory_spec_runbook_compiles():
    path = Path(__file__).resolve().parents[1] / "examples" / "theory_spec_runbook.json"
    spec, registry = load_path(str(path)).compile()
    assert "validate_math" in spec.components
    assert registry.has("theory_fast")


def test_aggregate_only_cli(tmp_path, monkeypatch):
    out = tmp_path / "theory_spec_report.json"
    # minimal unimath artifact
    um = tmp_path / "unimath_corpora.json"
    um.write_text(
        json.dumps(
            {
                "corpus_size": 3,
                "all_ok": True,
                "theorems": [],
                "insights": [],
                "significant_insights": [],
            }
        )
    )
    report = aggregate_report(
        root=tmp_path,
        phase_results={"math": {"ok": True}},
        artifacts={"unimath": "unimath_corpora.json"},
    )
    assert report["all_hard_gates_ok"]
    out.write_text(json.dumps(report))
    assert out.is_file()
