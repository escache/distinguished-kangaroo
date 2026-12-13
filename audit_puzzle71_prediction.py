#!/usr/bin/env python3
"""Launcher — implementation lives in `research/ctheory/audit_puzzle71_prediction.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent / "research/ctheory/audit_puzzle71_prediction.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
