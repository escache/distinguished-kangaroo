"""Focused correctness test for the generic hunt orchestrator."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_hunt_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "hunt_puzzle.py"
    spec = importlib.util.spec_from_file_location("hunt_puzzle", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_selftest_small_solved_key():
    hunt_puzzle = _load_hunt_module()
    assert hunt_puzzle.run_selftest(solved_n=60, radius=8)
