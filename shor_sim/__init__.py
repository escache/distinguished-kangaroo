"""Autonomous self-improving classical simulation of Shor's algorithm.

This package implements the framework described in the accompanying technical
report: a closed-loop system that couples three subprocesses --

* an *empirical* Monte-Carlo subprocess that runs the classical Shor procedure
  (Brent-based period finding + classical post-processing),
* a *mathematical analysis* subprocess that derives the optimal trial count from
  observed per-trial success probability, and
* an *improvement* subprocess that performs rule-based hill-climbing on the
  primary hyperparameter (trial count),

while deterministically scaling the bit length of the target integer ``N`` by
exactly one bit per self-improvement generation.

It also provides a standard quantum resource-estimation model so the exponential
classical scaling can be contrasted with the polynomial quantum scaling.
"""

from .core import (
    ShorResult,
    factor_fast,
    factor_with_shor,
    generate_semiprime,
    multiplicative_order,
    rust_available,
)
from .empirical import EmpiricalRecord, run_empirical_subprocess
from .analysis import AnalysisResult, analyse, optimal_trial_count
from .improvement import ImprovementResult, improve_parameters
from .quantum import QuantumResourceEstimate, estimate_quantum_resources
from .loop import GenerationRecord, Parameters, self_improving_shor
from .ecdsa import ECDSA_CANDIDATES, self_improving_ecdsa
from .reporting import append_jsonl, generation_to_dict, plot_trajectories, print_trajectory_table
from .bitcoin import BitcoinKeyTarget, get_key_target, load_known_keys, semiprime_from_private_key
from .circuit import (
    Gate,
    ShorCircuit,
    all_puzzle_circuit_reports,
    build_bitcoin_shor_circuit,
    build_shor_circuit,
    circuit_manifest,
    export_openqasm,
    manifest_json,
    puzzle_circuit_report,
    puzzle_circuit_report_by_number,
)

__all__ = [
    "ECDSA_CANDIDATES",
    "self_improving_ecdsa",
    "ShorResult",
    "factor_fast",
    "factor_with_shor",
    "generate_semiprime",
    "multiplicative_order",
    "rust_available",
    "EmpiricalRecord",
    "run_empirical_subprocess",
    "AnalysisResult",
    "analyse",
    "optimal_trial_count",
    "ImprovementResult",
    "improve_parameters",
    "QuantumResourceEstimate",
    "estimate_quantum_resources",
    "GenerationRecord",
    "Parameters",
    "self_improving_shor",
    "append_jsonl",
    "generation_to_dict",
    "plot_trajectories",
    "print_trajectory_table",
    "BitcoinKeyTarget",
    "get_key_target",
    "load_known_keys",
    "semiprime_from_private_key",
    "Gate",
    "ShorCircuit",
    "all_puzzle_circuit_reports",
    "build_bitcoin_shor_circuit",
    "build_shor_circuit",
    "circuit_manifest",
    "export_openqasm",
    "manifest_json",
    "puzzle_circuit_report",
    "puzzle_circuit_report_by_number",
]

__version__ = "0.2.0"
