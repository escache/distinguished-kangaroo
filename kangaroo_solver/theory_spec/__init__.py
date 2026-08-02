"""Unified theory specification harness for the puzzle-key corpus."""

from kangaroo_solver.theory_spec.aggregate import aggregate_report, load_artifact
from kangaroo_solver.theory_spec.phases import PHASE_ORDER, PhaseResult, run_phase, run_phases
from kangaroo_solver.theory_spec.report import render_markdown

__all__ = [
    "PHASE_ORDER",
    "PhaseResult",
    "aggregate_report",
    "load_artifact",
    "render_markdown",
    "run_phase",
    "run_phases",
]
