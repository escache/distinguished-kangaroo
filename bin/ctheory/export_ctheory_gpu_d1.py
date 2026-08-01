#!/usr/bin/env python3
"""Launcher — implementation lives in `research/ctheory/export_ctheory_gpu_d1.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "research/ctheory/export_ctheory_gpu_d1.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
