from kangaroo_solver.puzzle_db import PuzzleTarget

from shor_sim.circuit import all_puzzle_circuit_reports, puzzle_circuit_report_by_number
from shor_sim.quantum import estimate_quantum_resources


def test_puzzle_circuit_report_matches_bit_length():
    report = puzzle_circuit_report_by_number(10)
    assert report["puzzle"] == 10
    assert report["bits"] == 10
    assert report["circuit"]["bit_length"] == 10
    assert report["circuit"]["mod_exp_gates"] == 10**3


def test_all_puzzle_reports_cover_database():
    reports = all_puzzle_circuit_reports()
    assert len(reports) == 160
    assert reports[0]["puzzle"] == 1
    assert reports[-1]["puzzle"] == 160


def test_unknown_puzzle_raises():
    import pytest

    with pytest.raises(ValueError, match="unknown puzzle"):
        puzzle_circuit_report_by_number(999)


def test_platform_timings_serialised():
    report = puzzle_circuit_report_by_number(1)
    platforms = report["circuit"]["platforms"]
    assert "superconducting" in platforms
    assert "time_depth_human" in platforms["superconducting"]
