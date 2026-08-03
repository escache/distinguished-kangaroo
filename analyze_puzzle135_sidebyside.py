#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     KANGAROO/PUZZLE/ANALYZE_PUZZLE135_SIDEBYSIDE
# SYSTEM:      KANGAROO — registry subsystem PUZZLE
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:56Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""Launcher — implementation lives in `research/ctheory/analyze_puzzle135_sidebyside.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent / "research/ctheory/analyze_puzzle135_sidebyside.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
