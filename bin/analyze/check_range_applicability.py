#!/usr/bin/env python3
"""Launcher — implementation lives in `research/analysis/check_range_applicability.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "research/analysis/check_range_applicability.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
