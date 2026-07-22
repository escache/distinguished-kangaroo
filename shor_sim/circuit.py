"""Quantum circuit resource reports for Bitcoin puzzle targets."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from kangaroo_solver.puzzle_db import PuzzleTarget, get_puzzle, load_puzzles

from .quantum import QuantumResourceEstimate, estimate_quantum_resources


def _estimate_to_dict(est: QuantumResourceEstimate) -> dict[str, Any]:
    payload = asdict(est)
    payload["platforms"] = {
        name: {
            **asdict(timing),
            "time_depth_human": timing.time_depth_human,
            "time_sequential_human": timing.time_sequential_human,
        }
        for name, timing in est.platforms.items()
    }
    return payload


def puzzle_circuit_report(puzzle: PuzzleTarget) -> dict[str, Any]:
    """Build a JSON-serialisable Shor circuit report for one puzzle."""
    est = estimate_quantum_resources(puzzle.bits)
    return {
        "puzzle": puzzle.number,
        "bits": puzzle.bits,
        "range_min": hex(puzzle.range_min),
        "range_max": hex(puzzle.range_max),
        "address": puzzle.address,
        "solved": puzzle.solved,
        "kangaroo_eligible": puzzle.kangaroo_eligible,
        "circuit": _estimate_to_dict(est),
    }


def puzzle_circuit_report_by_number(puzzle_number: int) -> dict[str, Any]:
    puzzle = get_puzzle(puzzle_number)
    if puzzle is None:
        raise ValueError(f"unknown puzzle: {puzzle_number}")
    return puzzle_circuit_report(puzzle)


def all_puzzle_circuit_reports() -> list[dict[str, Any]]:
    return [puzzle_circuit_report(p) for p in load_puzzles()]
