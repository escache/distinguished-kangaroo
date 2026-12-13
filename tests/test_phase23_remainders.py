"""Tests for Phase 2/3 remainder analysis on known keys."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import analyze_phase23_remainders as p23

ROOT = Path(__file__).resolve().parents[1]


def test_corpus_covers_all_solved_keys():
    rows = p23.corpus_rows()
    from kangaroo_solver.puzzle_db import load_puzzles

    solved = sum(1 for p in load_puzzles() if p.private_key or p.number == 135)
    assert len(rows) == solved
    assert len(rows) >= 82


def test_puzzle_135_phase23():
    from kangaroo_solver.puzzle_db import get_puzzle

    row = p23.analyze_key(get_puzzle(135))
    assert row is not None
    assert row.n == 135
    assert row.d1_fill > 0.9
    assert row.delta2_feasible


def test_summary_has_phase_counts():
    summary = p23.summarize(p23.corpus_rows())
    assert summary["n_keys"] >= 82
    assert "d1_fill" in summary
    assert "delta2_fill" in summary
    assert summary["phase2_feasible"] >= 80


def test_cli_writes_report(tmp_path: Path):
    out_md = tmp_path / "phase23.md"
    out_json = tmp_path / "phase23.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "analyze_phase23_remainders.py"),
            "-o",
            str(out_md),
            "--json",
            str(out_json),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "Phase 2" in out_md.read_text()
    data = __import__("json").loads(out_json.read_text())
    assert len(data["keys"]) >= 82
