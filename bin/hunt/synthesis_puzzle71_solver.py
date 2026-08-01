#!/usr/bin/env python3
"""Launcher — implementation lives in `research/puzzles/synthesis_puzzle71_solver.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "research/puzzles/synthesis_puzzle71_solver.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
