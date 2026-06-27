"""Quantum resource-estimation model.

Provides estimates of the logical/physical qubit counts, gate complexity, and
**wall-clock runtime** for a fault-tolerant implementation of Shor's algorithm
at a given bit length ``b``.

Gate and qubit counts
---------------------
Logical qubits follow the textbook ``2b + O(log b)`` construction.
The surface-code distance ``d`` is derived from the standard relation

    d = ceil( 2 log(1/eps_L) / log(p_th / p_phys) )

The physical-to-logical overhead is ``~2d²`` per logical qubit (data +
syndrome + routing).  Gate complexity is ``O(b³)`` for modular exponentiation
and ``O(b²)`` for the QFT.

Wall-clock time
---------------
Two timing regimes are modelled:

* **Depth-limited** (``time_depth_s``): assumes a fault-tolerant machine with
  enough T-factories to execute each layer of the critical path in parallel.
  The circuit depth for textbook Shor with carry-lookahead adders is
  ``O(b²)`` Toffoli layers; each layer takes ``~5.5d`` surface-code cycles.

* **Sequential** (``time_sequential_s``): one T-factory services all Toffoli
  gates serially -- the minimum-qubit extreme.  Time = gate_count × toffoli_time.

Platform cycle times
~~~~~~~~~~~~~~~~~~~~
``cycle_time_us`` is the duration of one surface-code syndrome-extraction
round in microseconds.  Typical values:

* Superconducting (Google Willow, IBM Heron): 1 µs
* Neutral atom (QuEra Aquila):                10 µs
* Trapped ion (IonQ Forte):                  1 000 µs (1 ms)

Anchoring to published results
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Gidney & Ekerå (2021) report ``~8 hours`` with ``~20 million physical qubits``
for 2048-bit RSA using d=27, 1 µs cycles, and windowed arithmetic.  Our
textbook model (plain b³ gate count) is intentionally conservative; for
optimised implementations the constants shrink by roughly log(b) ≈ 11 at
2048 bits.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict


# Seconds per common time unit for formatting.
_UNITS = [
    (3.156e13, "My"),     # megayears
    (3.156e10, "ky"),     # kiloyears
    (3.156e7,  "yr"),
    (8.64e4,   "day"),
    (3600.0,   "hr"),
    (60.0,     "min"),
    (1.0,      "s"),
    (1e-3,     "ms"),
    (1e-6,     "µs"),
    (1e-9,     "ns"),
]


def _fmt_time(seconds: float) -> str:
    if seconds == float("inf") or seconds != seconds:
        return "∞"
    if seconds <= 0:
        return "0 s"
    for threshold, unit in _UNITS:
        if seconds >= threshold:
            val = seconds / threshold
            return f"{val:.3g} {unit}"
    return f"{seconds:.3e} s"


@dataclass(frozen=True)
class PlatformTiming:
    """Wall-clock time estimate for a specific hardware platform."""

    name: str
    cycle_time_us: float        # surface-code cycle time in microseconds
    toffoli_time_us: float      # time per logical Toffoli in microseconds
    time_depth_s: float         # depth-limited (many parallel factories)
    time_sequential_s: float    # sequential (one factory)

    @property
    def time_depth_human(self) -> str:
        return _fmt_time(self.time_depth_s)

    @property
    def time_sequential_human(self) -> str:
        return _fmt_time(self.time_sequential_s)


@dataclass(frozen=True)
class QuantumResourceEstimate:
    """Estimated quantum resources for factoring a ``bit_length``-bit integer."""

    bit_length: int
    logical_qubits: int
    code_distance: int
    physical_per_logical: int
    physical_qubits: int
    mod_exp_gates: int          # O(b³) Toffoli gates (modular exponentiation)
    qft_gates: int              # O(b²) gates (QFT)
    total_gates: int
    circuit_depth_toffoli: int  # O(b²) critical-path Toffoli layers
    toffoli_cycles: float       # surface-code cycles per logical Toffoli
    platforms: Dict[str, PlatformTiming] = field(default_factory=dict)


# Default platform cycle times (µs).
PLATFORMS = {
    "superconducting": 1.0,
    "neutral_atom":    10.0,
    "trapped_ion":     1000.0,
}


def estimate_quantum_resources(
    bit_length: int,
    *,
    physical_error_rate: float = 1e-3,
    target_logical_error_rate: float = 1e-12,
    toffoli_cycles_per_d: float = 5.5,
) -> QuantumResourceEstimate:
    """Estimate quantum resources and wall-clock runtimes for Shor's algorithm.

    Parameters
    ----------
    bit_length:
        Bit length of the integer to factor.
    physical_error_rate:
        Physical gate/measurement error rate (must be below ``~1e-2``).
    target_logical_error_rate:
        Target logical error rate per gate (default ``1e-12``).
    toffoli_cycles_per_d:
        Number of surface-code cycles per logical Toffoli gate, expressed as a
        multiple of the code distance ``d``.  The standard 15-to-1 magic-state
        distillation protocol takes approximately ``5.5d`` cycles (default).
    """
    if bit_length < 1:
        raise ValueError("bit_length must be positive")

    b = bit_length

    # Qubit model.
    logical_qubits = 2 * b + max(1, math.ceil(math.log2(max(b, 2))))
    threshold = 1e-2
    ratio = threshold / physical_error_rate
    if ratio <= 1.0:
        raise ValueError("physical_error_rate must be below the ~1e-2 threshold")
    distance = math.ceil(
        2.0 * math.log(1.0 / target_logical_error_rate) / math.log(ratio)
    )
    distance = max(3, distance | 1)
    physical_per_logical = 2 * distance * distance
    physical_qubits = logical_qubits * physical_per_logical

    # Gate counts.
    mod_exp_gates = b ** 3
    qft_gates = b ** 2
    total_gates = mod_exp_gates + qft_gates

    # Circuit depth: O(b²) Toffoli layers with carry-lookahead parallelism.
    # The 2b controlled modular multiplications each have depth ~4b, giving
    # 2b × 4b = 8b² layers total.
    circuit_depth_toffoli = 8 * b * b

    # Time per logical Toffoli = toffoli_cycles_per_d × d surface-code cycles.
    toffoli_cycles = toffoli_cycles_per_d * distance

    # Per-platform wall-clock estimates.
    platform_timings: Dict[str, PlatformTiming] = {}
    for pname, cycle_us in PLATFORMS.items():
        toffoli_time_us = toffoli_cycles * cycle_us
        # Depth-limited: one Toffoli time per critical-path layer.
        time_depth_s = circuit_depth_toffoli * toffoli_time_us * 1e-6
        # Sequential: gate count × Toffoli time.
        time_seq_s = total_gates * toffoli_time_us * 1e-6
        platform_timings[pname] = PlatformTiming(
            name=pname,
            cycle_time_us=cycle_us,
            toffoli_time_us=toffoli_time_us,
            time_depth_s=time_depth_s,
            time_sequential_s=time_seq_s,
        )

    return QuantumResourceEstimate(
        bit_length=b,
        logical_qubits=logical_qubits,
        code_distance=distance,
        physical_per_logical=physical_per_logical,
        physical_qubits=physical_qubits,
        mod_exp_gates=mod_exp_gates,
        qft_gates=qft_gates,
        total_gates=total_gates,
        circuit_depth_toffoli=circuit_depth_toffoli,
        toffoli_cycles=toffoli_cycles,
        platforms=platform_timings,
    )
