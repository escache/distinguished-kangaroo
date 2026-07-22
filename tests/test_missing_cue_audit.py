"""Tests for analyze_missing_cue.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_missing_cue_audit_runs():
    subprocess.run([sys.executable, "analyze_missing_cue.py"], check=True, cwd=Path(__file__).resolve().parents[1])
    data = json.loads(Path("output/missing_cue_audit.json").read_text())
    assert data["verdict"]["missing"]
    assert len(data["q_catalog"]) >= 4
    assert all(r["unknown"] == 11 for r in data["classification"]["classify"])
