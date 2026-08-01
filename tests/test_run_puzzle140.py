"""Tests for scripts/run_puzzle140.py one-shot launcher."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_run_puzzle140_anchor_compose(tmp_path):
    out = tmp_path / "gpu_p140"
    r = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/run_puzzle140.py"),
            "anchor",
            "--skip-calibrate",
            "-o",
            str(out),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert (out / "manifest.json").is_file()
    assert (out / "hunt_stack.json").is_file()
    configs = list(out.glob("p140_d1_*.txt"))
    assert 1 <= len(configs) <= 3
    assert "stack_ops" in r.stdout
