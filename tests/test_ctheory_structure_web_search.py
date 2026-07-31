"""Tests for the C-Theory web structural-analogue catalogue agent."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import research.scans.search_ctheory_structure_web as web

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research" / "scans" / "search_ctheory_structure_web.py"


def test_catalogue_has_no_identical_match():
    assert all(a.same_structure != "yes" for a in web.CATALOGUE)
    assert any(a.same_structure == "partial" for a in web.CATALOGUE)
    assert any("GLV" in a.name for a in web.CATALOGUE)
    assert any("Horner" in a.name for a in web.CATALOGUE)
    assert any("ternary" in a.name.lower() for a in web.CATALOGUE)


def test_horner_outranks_kangaroo_on_structure_score():
    by_name = {a.name: a for a in web.CATALOGUE}
    horner = next(a for a in web.CATALOGUE if "Horner" in a.name)
    kangaroo = next(a for a in web.CATALOGUE if "kangaroo" in a.name.lower())
    assert horner.score > kangaroo.score


def test_cli_writes_reports(tmp_path: Path):
    out_json = tmp_path / "hits.json"
    out_md = tmp_path / "hits.md"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    data = json.loads(out_json.read_text())
    assert data["meta"]["same_structure_yes"] == 0
    assert data["meta"]["count"] == len(web.CATALOGUE)
    assert "No published structure found" in out_md.read_text()
    assert "No identical" in proc.stdout


def test_runbook_validates():
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentflow",
            "runbook",
            "examples/ctheory_structure_web_runbook.json",
            "--validate-only",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
