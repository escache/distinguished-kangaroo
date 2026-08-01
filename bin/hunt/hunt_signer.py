#!/usr/bin/env python3
"""Launcher — implementation lives in `research/puzzles/hunt_signer.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "research/puzzles/hunt_signer.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
