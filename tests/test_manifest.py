import math

import pytest

from shor_sim.manifest import (
    MANIFEST_BIT_LENGTH,
    all_manifests256,
    build_manifest256,
    manifest256_by_number,
)
from kangaroo_solver.puzzle_db import get_puzzle


def test_manifest256_shape():
    manifest = manifest256_by_number(1)
    assert manifest["algorithm"] == "shor_factoring"
    assert manifest["bit_length"] == MANIFEST_BIT_LENGTH
    assert manifest["puzzle"] == 1
    assert manifest["registers"]["counting_qubits"] == 2 * MANIFEST_BIT_LENGTH
    assert manifest["registers"]["work_qubits"] == MANIFEST_BIT_LENGTH
    assert manifest["registers"]["total_qubits"] == 3 * MANIFEST_BIT_LENGTH
    assert manifest["gate_count_expanded"] == 0
    assert manifest["is_expanded"] is False
    assert math.gcd(manifest["base"], manifest["n"]) == 1


def test_manifest256_registers_complete():
    manifest = manifest256_by_number(71)
    counting = manifest["metadata"]["counting_register"]
    work = manifest["metadata"]["work_register"]
    assert counting == list(range(512))
    assert work == list(range(512, 768))
    assert len(counting) == manifest["registers"]["counting_qubits"]
    assert len(work) == manifest["registers"]["work_qubits"]


def test_manifest256_quantum_resources():
    manifest = manifest256_by_number(135)
    qr = manifest["quantum_resources"]
    b = MANIFEST_BIT_LENGTH
    assert qr["logical_qubits"] == 2 * b + 8
    assert qr["mod_exp_gates"] == b**3
    assert qr["qft_gates"] == b**2
    assert qr["circuit_depth_toffoli"] == 8 * b * b


def test_manifest256_n_hex_width():
    manifest = manifest256_by_number(10)
    assert len(manifest["n_hex"]) == 64
    assert int(manifest["n_hex"], 16) == manifest["n"]


def test_all_manifests256_count():
    manifests = all_manifests256()
    assert len(manifests) == 160
    assert manifests[0]["puzzle"] == 1
    assert manifests[-1]["puzzle"] == 160


def test_manifest256_deterministic():
    a = manifest256_by_number(42)
    b = manifest256_by_number(42)
    assert a["n"] == b["n"]
    assert a["base"] == b["base"]


def test_manifest256_puzzle_metadata():
    puzzle = get_puzzle(135)
    assert puzzle is not None
    manifest = build_manifest256(puzzle)
    assert manifest["metadata"]["address"] == puzzle.address
    assert manifest["metadata"]["solved"] == puzzle.solved


def test_unknown_puzzle_raises():
    with pytest.raises(ValueError, match="unknown puzzle"):
        manifest256_by_number(999)
