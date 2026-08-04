#!/usr/bin/env python3
"""Launcher — implementation lives in `research/analysis/search_early_key_relations.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent / "research/analysis/search_early_key_relations.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
