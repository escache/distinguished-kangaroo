#!/usr/bin/env python3
"""Launcher: Klarner–Rivest growth-rate bound backtest."""
from pathlib import Path
import runpy

runpy.run_path(
    str(Path(__file__).resolve().parent / "research" / "ctheory" / "backtest_klarner_rivest.py"),
    run_name="__main__",
)
