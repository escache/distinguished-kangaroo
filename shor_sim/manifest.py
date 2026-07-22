"""256-bit Shor factoring circuit manifests for Bitcoin puzzle targets."""

from __future__ import annotations

import math
import random
from typing import Any

from kangaroo_solver.puzzle_db import PuzzleTarget, get_puzzle, load_puzzles

from .core import generate_semiprime
from .quantum import estimate_quantum_resources

MANIFEST_BIT_LENGTH = 256
ALGORITHM = "shor_factoring"


def _choose_base(n: int, rng: random.Random) -> int:
    for _ in range(10_000):
        base = rng.randrange(2, n - 1)
        if math.gcd(base, n) == 1:
            return base
    raise ValueError(f"failed to find coprime base for n={n}")


def _puzzle_semiprime(puzzle_number: int, *, bit_length: int = MANIFEST_BIT_LENGTH) -> int:
    """Deterministic semiprime for a puzzle (reproducible from puzzle id)."""
    return generate_semiprime(bit_length, rng=random.Random(puzzle_number))


def _format_n_hex(n: int, *, bit_length: int = MANIFEST_BIT_LENGTH) -> str:
    width = (bit_length + 3) // 4
    return format(n, f"0{width}x")


def _quantum_resources_dict(bit_length: int) -> dict[str, int]:
    est = estimate_quantum_resources(bit_length)
    return {
        "logical_qubits": est.logical_qubits,
        "physical_qubits": est.physical_qubits,
        "code_distance": est.code_distance,
        "mod_exp_gates": est.mod_exp_gates,
        "qft_gates": est.qft_gates,
        "total_gates": est.total_gates,
        "circuit_depth_toffoli": est.circuit_depth_toffoli,
    }


def build_manifest256(puzzle: PuzzleTarget) -> dict[str, Any]:
    """Build a complete 256-bit Shor factoring manifest for one puzzle."""
    bit_length = MANIFEST_BIT_LENGTH
    n = _puzzle_semiprime(puzzle.number, bit_length=bit_length)
    rng = random.Random(puzzle.number + 1)
    base = _choose_base(n, rng)

    counting_qubits = 2 * bit_length
    work_qubits = bit_length
    total_qubits = counting_qubits + work_qubits

    return {
        "algorithm": ALGORITHM,
        "puzzle": puzzle.number,
        "n": n,
        "n_hex": _format_n_hex(n, bit_length=bit_length),
        "base": base,
        "bit_length": bit_length,
        "registers": {
            "counting_qubits": counting_qubits,
            "work_qubits": work_qubits,
            "total_qubits": total_qubits,
        },
        "gate_count_expanded": 0,
        "is_expanded": False,
        "quantum_resources": _quantum_resources_dict(bit_length),
        "metadata": {
            "algorithm": ALGORITHM,
            "puzzle": puzzle.number,
            "bits": puzzle.bits,
            "address": puzzle.address,
            "range_min": hex(puzzle.range_min),
            "range_max": hex(puzzle.range_max),
            "solved": puzzle.solved,
            "kangaroo_eligible": puzzle.kangaroo_eligible,
            "curve": "secp256k1",
            "manifest_bits": bit_length,
            "counting_register": list(range(counting_qubits)),
            "work_register": list(range(counting_qubits, total_qubits)),
        },
    }


def manifest256_by_number(puzzle_number: int) -> dict[str, Any]:
    puzzle = get_puzzle(puzzle_number)
    if puzzle is None:
        raise ValueError(f"unknown puzzle: {puzzle_number}")
    return build_manifest256(puzzle)


def all_manifests256() -> list[dict[str, Any]]:
    return [build_manifest256(p) for p in load_puzzles()]
