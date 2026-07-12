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


def test_decompose_tier_135_no_trailing_shows_lead_branch():
    r = subprocess.run(
        [sys.executable, "decompose.py", "tier", "135", "--no-trailing"],
        capture_output=True,
        text=True,
        cwd="/workspace",
    )
    assert r.returncode == 0
    assert "Lead branch" in r.stdout
    assert "667,393,900" in r.stdout
    assert "02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16" in r.stdout


def test_decompose_delta2_gap5_branch():
    r = subprocess.run(
        [sys.executable, "decompose.py", "delta2", "135", "--r2", "31704", "--c2", "0"],
        capture_output=True,
        text=True,
        cwd="/workspace",
    )
    assert r.returncode == 0
    assert "667,393,900" in r.stdout
    assert "gap5" in r.stdout
    assert "02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16" in r.stdout


def test_decompose_branch_defaults_to_hint0():
    r = subprocess.run(
        [
            sys.executable,
            "decompose.py",
            "branch",
            "--r2",
            "31704",
            "--c2",
            "0",
            "--c1",
            "2",
        ],
        capture_output=True,
        text=True,
        cwd="/workspace",
    )
    assert r.returncode == 0
    assert "667,393,900" in r.stdout
    assert "hint[0]" in r.stdout
    assert "wild Q = P−base·G:" in r.stdout
    assert "02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16" in r.stdout
