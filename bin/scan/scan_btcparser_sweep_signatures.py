#!/usr/bin/env python3
"""Launcher — implementation lives in `research/scans/scan_btcparser_sweep_signatures.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent.parent / "research/scans/scan_btcparser_sweep_signatures.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
