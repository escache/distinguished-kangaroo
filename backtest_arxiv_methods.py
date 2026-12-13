#!/usr/bin/env python3
"""Launcher: arXiv ECDSA misuse methods synthetic backtest."""
from pathlib import Path
import runpy

runpy.run_path(
    str(Path(__file__).resolve().parent / "research" / "ctheory" / "backtest_arxiv_methods.py"),
    run_name="__main__",
)
