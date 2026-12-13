"""Tests for undecomposed remainder level analysis."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import analyze_undecomposed_levels as undecomp

ROOT = Path(__file__).resolve().parents[1]


def test_remainder_levels_cover_standard_fields():
    fields = {f for _, _, f in undecomp.REMAINDER_LEVELS}
    assert {"d1", "delta2", "delta3", "delta4", "delta5"} <= fields


def test_steps_for_known_key():
    k = 0x4000  # puzzle 15
    steps = undecomp.steps_for_key(k, max_level=5)
    assert len(steps) == 5
    d1 = next(s for s in steps if s.field == "d1")
    assert d1.recursable
    assert d1.parent_r > 0
    assert 0 <= d1.sub_c0 <= 2


def test_corpus_summary_has_d1():
    summary = undecomp.corpus_summary(min_n=1, max_level=5)
    assert "d1" in summary
    assert summary["d1"]["n_keys"] >= 80


def test_cli_writes_report(tmp_path: Path):
    out_md = tmp_path / "undecomposed.md"
    out_json = tmp_path / "undecomposed.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "analyze_undecomposed_levels.py"),
            "-o",
            str(out_md),
            "--json",
            str(out_json),
            "--puzzle",
            "130",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "undecomposed remainder" in out_md.read_text().lower()
    assert out_json.read_text().startswith("{")
