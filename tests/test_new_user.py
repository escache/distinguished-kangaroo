"""New-user onboarding: hello.af and welcome tour."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from agentflow.af_compile import compile_file
from agentflow.context import RunContext
from agentflow.harness import Harness

ROOT = Path(__file__).resolve().parents[1]
HELLO = ROOT / "examples" / "hello.af"


def test_hello_af_runs():
    bundle = compile_file(str(HELLO))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "hello", RunContext()
    )
    assert report.passed
    assert len(report.outcomes) == 2


def test_welcome_cli(tmp_path, monkeypatch):
    db = tmp_path / "welcome.db"
    monkeypatch.setenv("AGENTFLOW_STORE", str(db))
    proc = subprocess.run(
        [sys.executable, "-m", "agentflow", "welcome", "-q"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Welcome to AgentFlow" in proc.stdout
    assert "You're set up" in proc.stdout
    assert "hello" in proc.stdout.lower()
