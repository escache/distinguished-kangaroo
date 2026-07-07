"""Tests for decompose.py CLI helpers."""

from __future__ import annotations

import subprocess
import sys


def test_decompose_trailing_key():
    r = subprocess.run(
        [sys.executable, "decompose.py", "key", hex(0x677C41C59A37363851BBA21A2DB1A8EB95)],
        capture_output=True,
        text=True,
        cwd="/workspace",
    )
    assert r.returncode == 0
    assert "R2=32,003" in r.stdout
    assert "round-trip=OK" in r.stdout


def test_decompose_tier_135():
    r = subprocess.run(
        [sys.executable, "decompose.py", "tier", "135"],
        capture_output=True,
        text=True,
        cwd="/workspace",
    )
    assert r.returncode == 0
    assert "S3=" in r.stdout and "31" in r.stdout
    assert "TRAILING" in r.stdout
