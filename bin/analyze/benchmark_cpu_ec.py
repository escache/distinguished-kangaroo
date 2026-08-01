#!/usr/bin/env python3
"""Launcher — implementation lives in `benchmarks/benchmark_cpu_ec.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "benchmarks/benchmark_cpu_ec.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
