"""Quantum circuit specification for Shor's algorithm.

Builds the textbook Shor factoring circuit structure for a ``bit_length``-bit
semiprime ``N`` with modular-exponentiation base ``a``.  For small ``N`` the
circuit is expanded to explicit gates and exported as OpenQASM 2.0; for
256-bit / 32-byte Bitcoin targets a structural manifest is emitted instead
(the full gate list would be ~10¹¹ gates).

Also provides lightweight per-puzzle resource reports from ``puzzle_targets.csv``.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator

from kangaroo_solver.puzzle_db import PuzzleTarget, get_puzzle, load_puzzles

from .quantum import QuantumResourceEstimate, estimate_quantum_resources


@dataclass(frozen=True)
class Gate:
    """A single quantum gate in the circuit IR."""

    name: str
    qubits: tuple[int, ...]
    params: tuple[float, ...] = ()


@dataclass
class ShorCircuit:
    """Shor factoring circuit for ``N`` with base ``a``."""

    n: int
    base: int
    bit_length: int
    counting_qubits: int
    work_qubits: int
    total_qubits: int
    gates: list[Gate] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def is_expanded(self) -> bool:
        return len(self.gates) > 0


def _bit_length(n: int) -> int:
    return max(1, n.bit_length())


def _counting_register_size(n: int) -> int:
    """Qubits in the counting (phase-estimation) register."""
    return 2 * _bit_length(n)


def build_shor_circuit(
    n: int,
    base: int,
    *,
    expand_gates: bool | None = None,
    max_expand_bits: int = 12,
) -> ShorCircuit:
    """Build a Shor circuit for factoring semiprime ``N`` with base ``a``.

    Parameters
    ----------
    n:
        Semiprime to factor.
    base:
        Coprime base for controlled modular exponentiation.
    expand_gates:
        If ``True``, emit explicit gates (only feasible for small ``N``).
        If ``None``, auto-expand when ``n.bit_length() <= max_expand_bits``.
    max_expand_bits:
        Maximum bit length for automatic gate expansion.
    """
    if n < 4:
        raise ValueError("N must be at least 4")
    if base < 2 or math.gcd(base, n) != 1:
        raise ValueError("base must satisfy 2 <= a < N and gcd(a, N) = 1")

    b = _bit_length(n)
    counting = _counting_register_size(n)
    work = b
    total = counting + work

    if expand_gates is None:
        expand_gates = b <= max_expand_bits

    circuit = ShorCircuit(
        n=n,
        base=base,
        bit_length=b,
        counting_qubits=counting,
        work_qubits=work,
        total_qubits=total,
        metadata={
            "algorithm": "shor_factoring",
            "counting_register": list(range(0, counting)),
            "work_register": list(range(counting, total)),
        },
    )

    if expand_gates:
        circuit.gates = list(_expand_shor_gates(n, base, counting, work))

    return circuit


def _expand_shor_gates(
    n: int,
    base: int,
    counting: int,
    work: int,
) -> Iterator[Gate]:
    """Explicit gate list for small-N Shor (textbook construction)."""
    work_start = counting

    # |0...0>|1⟩  →  work register to |1⟩
    yield Gate("x", (work_start,))

    # Hadamard on counting register.
    for q in range(counting):
        yield Gate("h", (q,))

    # Controlled modular exponentiation U_a^{2^j}.
    for j in range(counting):
        exp = pow(base, 1 << j, n)
        yield from _modular_mult_gates(n, exp, j, work_start, work)

    # Inverse QFT on counting register.
    yield from _inverse_qft_gates(counting)

    # Measure counting register.
    for q in range(counting):
        yield Gate("measure", (q,))


def _inverse_qft_gates(n_qubits: int) -> Iterator[Gate]:
    """Inverse QFT on qubits ``0 .. n_qubits-1``."""
    for j in range(n_qubits):
        yield Gate("h", (j,))
        for k in range(j + 1, n_qubits):
            angle = -math.pi / (1 << (k - j))
            yield Gate("cu1", (k, j), (angle,))


def _modular_mult_gates(
    modulus: int,
    multiplier: int,
    control: int,
    work_start: int,
    work_bits: int,
) -> Iterator[Gate]:
    """Controlled multiply-by-``multiplier`` mod ``modulus`` on work register.

    For small moduli this uses a classical precomputed permutation on basis
    states, decomposed into Toffoli/CNOT gates.  Only feasible when
    ``modulus < 2**work_bits`` and ``modulus`` is small.
    """
    if multiplier % modulus == 1:
        return

    dim = 1 << work_bits
    perm = [0] * dim
    for x in range(dim):
        if x < modulus:
            perm[x] = (x * multiplier) % modulus
        else:
            perm[x] = x

    # Simple decomposition: for each destination, flip controls to route |x> → |perm[x]>.
    # This is exponential in work_bits but fine for demo sizes (≤12 bits).
    for src in range(min(modulus, dim)):
        dst = perm[src]
        if src == dst:
            continue
        yield from _apply_perm_gate(control, work_start, work_bits, src, dst)


def _apply_perm_gate(
    control: int,
    work_start: int,
    work_bits: int,
    src: int,
    dst: int,
) -> Iterator[Gate]:
    """Controlled swap of basis |src> and |dst> on work register (XOR trick)."""
    src_bits = [(work_start + i) for i in range(work_bits) if (src >> i) & 1]
    dst_bits = [(work_start + i) for i in range(work_bits) if (dst >> i) & 1]
    # Flip src → |dst⟩ via X on differing bits.
    for q in src_bits:
        yield Gate("cx", (control, q))
    for q in dst_bits:
        if q not in src_bits:
            yield Gate("cx", (control, q))
    for q in src_bits:
        if q not in dst_bits:
            yield Gate("cx", (control, q))


def build_bitcoin_shor_circuit(
    private_key: int,
    *,
    bit_length: int = 256,
    expand_gates: bool | None = None,
) -> ShorCircuit:
    """Build a 256-bit Shor circuit from a 32-byte Bitcoin private key."""
    from .bitcoin import semiprime_from_private_key

    n, _p, _q, base = semiprime_from_private_key(private_key, bit_length=bit_length)
    circuit = build_shor_circuit(n, base, expand_gates=expand_gates)
    circuit.metadata["private_key_hex"] = f"{private_key:064x}"
    circuit.metadata["bit_length_target"] = bit_length
    return circuit


def circuit_manifest(circuit: ShorCircuit) -> dict:
    """JSON-serialisable manifest for a Shor circuit."""
    resources = estimate_quantum_resources(circuit.bit_length)
    return {
        "algorithm": "shor_factoring",
        "n": circuit.n,
        "n_hex": f"{circuit.n:x}",
        "base": circuit.base,
        "bit_length": circuit.bit_length,
        "registers": {
            "counting_qubits": circuit.counting_qubits,
            "work_qubits": circuit.work_qubits,
            "total_qubits": circuit.total_qubits,
        },
        "gate_count_expanded": len(circuit.gates),
        "is_expanded": circuit.is_expanded,
        "quantum_resources": {
            "logical_qubits": resources.logical_qubits,
            "physical_qubits": resources.physical_qubits,
            "code_distance": resources.code_distance,
            "mod_exp_gates": resources.mod_exp_gates,
            "qft_gates": resources.qft_gates,
            "total_gates": resources.total_gates,
            "circuit_depth_toffoli": resources.circuit_depth_toffoli,
        },
        "metadata": circuit.metadata,
    }


def export_openqasm(circuit: ShorCircuit, name: str = "shor_circuit") -> str:
    """Export an expanded circuit as OpenQASM 2.0."""
    if not circuit.is_expanded:
        raise ValueError(
            f"circuit has {circuit.bit_length} bits; gate expansion only "
            f"available for small N (use expand_gates=True with bit_length <= 12)"
        )

    lines = [
        "OPENQASM 2.0;",
        f'include "qelib1.inc";',
        f"qreg q[{circuit.total_qubits}];",
        f"creg c[{circuit.counting_qubits}];",
        "",
    ]

    for gate in circuit.gates:
        if gate.name == "h":
            lines.append(f"h q[{gate.qubits[0]}];")
        elif gate.name == "x":
            lines.append(f"x q[{gate.qubits[0]}];")
        elif gate.name == "cx":
            lines.append(f"cx q[{gate.qubits[0]}],q[{gate.qubits[1]}];")
        elif gate.name == "cu1":
            theta = gate.params[0]
            c, t = gate.qubits
            lines.append(f"cu1({theta}) q[{c}],q[{t}];")
        elif gate.name == "measure":
            lines.append(f"measure q[{gate.qubits[0]}] -> c[{gate.qubits[0]}];")
        else:
            lines.append(f"// unsupported gate: {gate.name}")

    return "\n".join(lines) + "\n"


def export_openqasm_file(circuit: ShorCircuit, path: str) -> None:
    """Write OpenQASM to ``path``."""
    with open(path, "w") as f:
        f.write(export_openqasm(circuit))


def manifest_json(circuit: ShorCircuit, indent: int = 2) -> str:
    """Return a pretty-printed JSON manifest."""
    return json.dumps(circuit_manifest(circuit), indent=indent)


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
    """Build a JSON-serialisable Shor circuit resource report for one puzzle."""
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
