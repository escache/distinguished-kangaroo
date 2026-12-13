"""Pollard's kangaroo solve pipeline for Bitcoin puzzle distinguished points."""

from .collision import (
    ClassifiedPoint,
    Collision,
    SolveResult,
    classify_point_for_puzzle,
    detect_collisions,
    find_verified_key_for_puzzle,
)
from .dp_parser import DistinguishedPoint, ParseResult, parse_file
from .export import export_dp_set, export_kangaroo_config, export_work_report
from .phase import (
    PhaseSolveResult,
    TamePhaseResult,
    WildPhaseResult,
    export_tame_table,
    load_tame_table,
    run_tame_phase,
    run_wild_phase,
    solve_two_phase,
)
from .puzzle_db import PuzzleTarget, get_puzzle, kangaroo_targets, load_puzzles
from .reduction import candidate_windows, rank_windows, reduction_techniques

__all__ = [
    "ClassifiedPoint",
    "Collision",
    "DistinguishedPoint",
    "ParseResult",
    "PhaseSolveResult",
    "PuzzleTarget",
    "SolveResult",
    "TamePhaseResult",
    "WildPhaseResult",
    "candidate_windows",
    "classify_point_for_puzzle",
    "detect_collisions",
    "export_dp_set",
    "export_kangaroo_config",
    "export_tame_table",
    "export_work_report",
    "find_verified_key_for_puzzle",
    "get_puzzle",
    "kangaroo_targets",
    "load_puzzles",
    "load_tame_table",
    "parse_file",
    "rank_windows",
    "reduction_techniques",
    "run_tame_phase",
    "run_wild_phase",
    "solve_two_phase",
]
