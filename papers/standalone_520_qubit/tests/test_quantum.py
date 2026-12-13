import pytest

from shor_sim.quantum import estimate_quantum_resources


def test_logical_qubits_scale_linearly():
    e10 = estimate_quantum_resources(10)
    e20 = estimate_quantum_resources(20)
    assert e10.logical_qubits >= 2 * 10
    assert e20.logical_qubits >= 2 * 20
    assert e20.logical_qubits > e10.logical_qubits


def test_gate_complexity_polynomial():
    b = 28
    e = estimate_quantum_resources(b)
    assert e.mod_exp_gates == b**3
    assert e.qft_gates == b**2
    assert e.total_gates == b**3 + b**2


def test_physical_qubits_positive_and_monotonic():
    prev = 0
    for b in (10, 20, 28, 2048):
        e = estimate_quantum_resources(b)
        assert e.physical_qubits > 0
        assert e.physical_qubits > prev
        prev = e.physical_qubits


def test_distance_is_odd_and_reasonable():
    e = estimate_quantum_resources(20)
    assert e.code_distance % 2 == 1
    assert e.code_distance >= 3


def test_invalid_bit_length():
    with pytest.raises(ValueError):
        estimate_quantum_resources(0)


def test_invalid_error_rate():
    with pytest.raises(ValueError):
        estimate_quantum_resources(20, physical_error_rate=0.1)
