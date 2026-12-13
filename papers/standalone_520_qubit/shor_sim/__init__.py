"""Standalone exports for the 520-qubit Shor resource paper."""

from .quantum import (
    PROFILES,
    QuantumResourceEstimate,
    code_distance,
    code_distance_total_failure,
    compare_profiles,
    estimate_quantum_resources,
)

__all__ = [
    "PROFILES",
    "QuantumResourceEstimate",
    "code_distance",
    "code_distance_total_failure",
    "compare_profiles",
    "estimate_quantum_resources",
]
