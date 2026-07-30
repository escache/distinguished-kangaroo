"""Tests for puzzle #140 hunt plan and anchor export."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from kangaroo_solver.hunt_plan import anchor_r2_targets, calibration_summary, default_r2_pct
from kangaroo_solver.wrapped_export import build_anchor_slots, tier_r2_pct


def test_default_r2_pct_wider_at_140():
    assert tier_r2_pct("focus", 135) == 0.03
    assert tier_r2_pct("focus", 140) == 0.05
    assert default_r2_pct(140, "normal") == 0.05


def test_anchor_slots_distinct_r2():
    slots = build_anchor_slots(140, max_anchors=3)
    assert 1 <= len(slots) <= 3
    r2s = [s["r2"] for s in slots]
    assert len(r2s) == len(set(r2s))
    assert all(s["phase3_mode"] == "d1" for s in slots)
    assert all(s["c1"] == 2 for s in slots)


def test_calibration_summary_140():
    cal = calibration_summary(140)
    assert cal["puzzle"] == 140
    assert cal["s3"] == 35
    assert cal["lattice_count"] > 3000
    assert cal["classical_ops_bits"] > 68


def test_anchor_targets_include_fused():
    labels = {a.label for a in anchor_r2_targets(140)}
    assert "fused" in labels


def test_factsheet_pdf_generated():
    repo = Path(__file__).resolve().parents[1]
    r = subprocess.run(
        [sys.executable, str(repo / "scripts" / "generate_puzzle140_factsheet.py")],
        capture_output=True,
        text=True,
        cwd=repo,
    )
    assert r.returncode == 0, r.stderr
    pdf = repo / "output" / "puzzle140_factsheet.pdf"
    assert pdf.is_file() and pdf.stat().st_size > 1000


def test_setup_puzzle140_generates_playbook(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(repo)
    r = subprocess.run(
        [sys.executable, "scripts/setup_puzzle140.py"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    assert (repo / "output" / "puzzle140_playbook.md").is_file()
    assert (repo / "docs" / "puzzle140" / "README.md").is_file()
    text = (repo / "output" / "puzzle140_playbook.md").read_text()
    assert "mermaid" in text
    assert "#140" in text or "#140" in text
