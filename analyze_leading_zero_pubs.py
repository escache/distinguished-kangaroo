#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_LEADING_ZERO_PUBS
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:51Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""Launcher — implementation lives in `research/analysis/analyze_leading_zero_pubs.py`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent / "research/analysis/analyze_leading_zero_pubs.py"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
