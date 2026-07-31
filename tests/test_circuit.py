"""Tests for Shor quantum circuit builder and Bitcoin key mapping."""

import json
import math

import pytest

from shor_sim.bitcoin import get_key_target, load_known_keys, semiprime_from_private_key
from shor_sim.circuit import (
    all_puzzle_circuit_reports,
    build_bitcoin_shor_circuit,
    build_shor_circuit,
    circuit_manifest,
    export_openqasm,
    puzzle_circuit_report_by_number,
)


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
    with pytest.raises(ValueError, match="unknown puzzle"):
        puzzle_circuit_report_by_number(999)


def test_platform_timings_serialised():
    report = puzzle_circuit_report_by_number(1)
    platforms = report["circuit"]["platforms"]
    assert "superconducting" in platforms
    assert "time_depth_human" in platforms["superconducting"]


def test_load_known_keys_count():
    keys = load_known_keys()
    assert len(keys) >= 80
    assert all(t.private_key > 0 for t in keys)
    assert all(t.n.bit_length() >= 200 for t in keys)


def test_puzzle_1_key():
    t = get_key_target(1)
    assert t is not None
    assert t.private_key == 1
    assert t.private_key_hex == "0" * 63 + "1"
    assert math.gcd(t.base, t.n) == 1
    assert t.p == t.q or t.n == t.p * t.q


def test_semiprime_from_private_key_256_bits():
    key = int("0" * 63 + "7", 16)  # puzzle #3
    n, p, q, base = semiprime_from_private_key(key, bit_length=256)
    assert n == p * q
    assert n.bit_length() >= 250
    assert math.gcd(base, n) == 1


def test_shor_circuit_registers_256_bit():
    key = get_key_target(10).private_key
    circuit = build_bitcoin_shor_circuit(key, bit_length=256)
    assert circuit.bit_length >= 254  # semiprime product of two ~128-bit primes
    assert circuit.counting_qubits == 2 * circuit.bit_length
    assert circuit.work_qubits == circuit.bit_length
    assert circuit.total_qubits == circuit.counting_qubits + circuit.work_qubits
    assert not circuit.is_expanded


def test_circuit_manifest_json_serialisable():
    circuit = build_bitcoin_shor_circuit(1, bit_length=256)
    m = circuit_manifest(circuit)
    text = json.dumps(m)
    loaded = json.loads(text)
    assert loaded["bit_length"] == 256
    assert loaded["registers"]["total_qubits"] == 768
    assert loaded["quantum_resources"]["physical_qubits"] > 0


def test_small_circuit_expansion_and_openqasm():
    # Tiny semiprime for gate expansion: 15 = 3 * 5
    circuit = build_shor_circuit(15, 7, expand_gates=True)
    assert circuit.is_expanded
    assert len(circuit.gates) > 0
    qasm = export_openqasm(circuit)
    assert "OPENQASM 2.0" in qasm
    assert "qreg q[" in qasm
    assert "measure" in qasm


def test_derived_semiprime_structure():
    """Verify semiprime derivation produces valid Shor inputs."""
    key = get_key_target(5).private_key
    n, p, q, base = semiprime_from_private_key(key, bit_length=256)
    assert n == p * q
    assert p != q
    assert n.bit_length() >= 254
    assert math.gcd(base, n) == 1


def test_invalid_base_raises():
    with pytest.raises(ValueError):
        build_shor_circuit(15, 3)  # gcd(3, 15) != 1
