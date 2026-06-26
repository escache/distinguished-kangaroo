"""Quantum resource-estimation model.

Provides standard textbook estimates of the logical/physical qubit counts and
gate complexity for a fault-tolerant implementation of Shor's algorithm at a
given bit length ``b``. These illustrate the polynomial quantum scaling that
contrasts with the exponential classical cost measured by the simulator.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class QuantumResourceEstimate:
    """Estimated quantum resources for factoring a ``bit_length``-bit integer."""

    bit_length: int
    logical_qubits: int
    code_distance: int
    physical_per_logical: int
    physical_qubits: int
    mod_exp_gates: int
    qft_gates: int
    total_gates: int


def estimate_quantum_resources(
    bit_length: int,
    *,
    physical_error_rate: float = 1e-3,
    target_logical_error_rate: float = 1e-12,
) -> QuantumResourceEstimate:
    """Estimate quantum resources for Shor's algorithm at ``bit_length`` bits.

    Logical qubits follow the textbook ``2b + O(log b)`` construction. The
    surface-code distance is derived from the standard relation
    ``d ~ 2 * log(1/eps) / log(p_th / p)`` (with threshold ``p_th ~ 1e-2``), and
    the physical-to-logical overhead is ``~2 d^2`` qubits per logical qubit
    (data + syndrome + routing). Gate complexity is ``O(b^3)`` for modular
    exponentiation and ``O(b^2)`` for the QFT.
    """
    if bit_length < 1:
        raise ValueError("bit_length must be positive")

    b = bit_length
    logical_qubits = 2 * b + max(1, math.ceil(math.log2(max(b, 2))))

    threshold = 1e-2
    ratio = threshold / physical_error_rate
    if ratio <= 1.0:
        raise ValueError("physical_error_rate must be below the ~1e-2 threshold")
    distance = math.ceil(
        2.0 * math.log(1.0 / target_logical_error_rate) / math.log(ratio)
    )
    distance = max(3, distance | 1)  # odd distance, at least 3

    physical_per_logical = 2 * distance * distance
    physical_qubits = logical_qubits * physical_per_logical

    mod_exp_gates = b**3
    qft_gates = b**2
    total_gates = mod_exp_gates + qft_gates

    return QuantumResourceEstimate(
        bit_length=b,
        logical_qubits=logical_qubits,
        code_distance=distance,
        physical_per_logical=physical_per_logical,
        physical_qubits=physical_qubits,
        mod_exp_gates=mod_exp_gates,
        qft_gates=qft_gates,
        total_gates=total_gates,
    )
