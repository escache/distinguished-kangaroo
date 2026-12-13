#!/usr/bin/env python3
"""Launcher: JoC methods corpus backtest."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parent / "research" / "ctheory" / "backtest_joc_methods.py"), run_name="__main__")
