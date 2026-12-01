"""Quantum resource-estimation model and published-profile comparison.

Two layers live here:

1. **Parametric model** (``estimate_quantum_resources``): a simplified, fully
   closed-form *lower-bound / sensitivity* model for fault-tolerant Shor at a
   given bit length.  It is intentionally textbook (plain ``b**3`` gate
   count, ``2b + O(log b)`` register, surface code with a per-gate error
   convention) so every number is auditable.  It is NOT a complete-circuit
   estimate: the logical count is register-only (no workspace for reversible
   arithmetic), the physical count covers data patches only (``2d**2`` per
   logical qubit — no magic-state factories, routing, buffers, or factory
   throughput), and the code distance follows a per-gate convention rather
   than a total-failure budget over the whole spacetime volume.

2. **Profile comparison** (``ResourceProfile`` / ``compare_profiles``):
   normalized comparison of the parametric model against *published, complete
   Shor-for-ECDLP circuit estimates* at the same bit length:

   * Babbush et al. 2026 (arXiv:2603.28846) — 256-bit ECDLP: <1,200 logical
     qubits / <90M Toffoli, or <1,450 logical / <70M Toffoli; minutes on a
     superconducting machine (p_phys = 1e-3, planar) with <500K physical
     qubits.
   * Luo et al. 2026 (arXiv:2607.13816) — space-efficient complete ECDLP
     circuit: ``3n + 6 floor(log2 n) + O(1)`` logical qubits and
     ``1056 n**3 / log2(n) + O(n**2)`` Toffoli; 835 logical qubits at
     n = 256.
   * Chevignard et al., EUROCRYPT 2026 — 1,098 logical qubits at n = 256
     (as cited in arXiv:2607.13816).

   Use the parametric model for sensitivity sweeps; use the published
   profiles when quoting resource numbers for a real machine.

Gate and qubit counts (parametric model)
----------------------------------------
Logical qubits follow the textbook ``2b + O(log b)`` construction.
The surface-code distance ``d`` is derived from

    d = ceil( 2 log(1/p_L) / log(p_th / p_phys) )

with ``p_th = 1e-2``.  ``distance_mode="total_failure"`` instead derives
``d`` from a whole-circuit failure budget (first order
``P_fail ~= volume * p_gate(d)``), which is the more correct convention for
published-style estimates.  The physical-to-logical overhead is
``~2d**2`` per logical qubit (data patch only).  Gate complexity is
``O(b**3)`` for modular exponentiation and ``O(b**2)`` for the QFT.

Wall-clock time
---------------
Two timing regimes, each with its stated T-factory assumption:

* **Depth-limited** (``time_depth_s``): enough parallel T-factories that a
  distilled T state is available every code cycle; the critical path then
  costs **one code cycle per Toffoli layer**, plus a one-time distillation
  pipeline fill (``5.5d`` cycles).  This is the many-qubit extreme.
* **Sequential** (``time_sequential_s``): one 15-to-1 T-factory services all
  Toffoli gates serially — each Toffoli takes ``5.5d`` code cycles.  This is
  the minimum-qubit extreme.

Do NOT multiply circuit depth by the 5.5d-cycle Toffoli time in the
depth-limited regime: that double-counts distillation (the historical bug
that inflated the depth-limited estimate by ``5.5d``x).

Platform cycle times
~~~~~~~~~~~~~~~~~~~~
``cycle_time_us`` is one surface-code syndrome-extraction round in
microseconds:

* Superconducting (Google Willow, IBM Heron): 1 us
* Neutral atom (QuEra Aquila):                10 us
* Trapped ion (IonQ Forte):                  1 000 us (1 ms)

Anchoring to published results
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Gidney & Ekerå (2021) report ``~8 hours`` with ``~20 million physical
qubits`` for 2048-bit RSA using d=27, 1 us cycles, and windowed arithmetic.
The parametric model (plain b**3 gate count) is intentionally conservative;
for optimised implementations the gate constants shrink by roughly
log(b) at 2048 bits.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

# Seconds per common time unit for formatting.
_UNITS = [
    (60 * 60 * 24, "day"),
    (60 * 60, "hr"),
    (60, "min"),
    (1, "s"),
]


def _fmt_time(seconds: float) -> str:
    if seconds == float("inf") or seconds != seconds:
        return "inf"
    for div, label in _UNITS:
        if seconds >= div or div == 1:
            value = seconds / div
            if value >= 100:
                return f"{value:.0f} {label}"
            return f"{value:.2f} {label}"
    return f"{seconds:.3e} s"


@dataclass(frozen=True)
class PlatformTiming:
    """Wall-clock time estimate for a specific hardware platform."""

    name: str
    cycle_time_us: float        # surface-code cycle time in microseconds
    toffoli_time_us: float      # time per logical Toffoli in microseconds (sequential regime)
    time_depth_s: float         # depth-limited (many parallel factories, cycle-limited path)
    time_sequential_s: float    # sequential (one factory, 5.5d cycles per Toffoli)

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
    toffoli_cycles: float       # surface-code cycles per logical Toffoli (sequential regime)
    platforms: Dict[str, PlatformTiming] = field(default_factory=dict)


# Default platform cycle times (µs).
PLATFORMS = {
    "superconducting": 1.0,
    "neutral_atom":    10.0,
    "trapped_ion":     1000.0,
}

_THRESHOLD = 1e-2


def code_distance(
    physical_error_rate: float,
    p_logical_per_gate: float,
    threshold: float = _THRESHOLD,
) -> int:
    """Surface-code distance for a *per-gate* logical error target.

    ``d = ceil(2 log(1/p_L) / log(p_th / p_phys))``, rounded to odd, >= 3.

    Per-gate convention: it does not account for the total spacetime volume
    of the computation — see ``code_distance_total_failure`` for that.
    """
    if physical_error_rate >= threshold:
        raise ValueError("physical_error_rate must be below the ~1e-2 threshold")
    if not (0.0 < p_logical_per_gate < 1.0):
        raise ValueError("p_logical_per_gate must be in (0, 1)")
    ratio = threshold / physical_error_rate
    distance = math.ceil(
        2.0 * math.log(1.0 / p_logical_per_gate) / math.log(ratio)
    )
    return max(3, distance | 1)


def code_distance_total_failure(
    physical_error_rate: float,
    total_failure_budget: float,
    spacetime_volume: int,
    threshold: float = _THRESHOLD,
) -> int:
    """Distance from a *total* failure budget over the whole computation.

    First-order, uncorrelated: ``P_fail ~= volume * p_gate(d)``.  Requiring
    ``P_fail <= total_failure_budget`` gives the per-gate target
    ``p_gate <= total_failure_budget / volume``, which is fed to
    ``code_distance``.  Because the per-gate target relaxes as the circuit
    grows, ``d`` (and hence the physical qubit count) no longer depends on
    the target in the same way — this is the convention used to compare
    against published estimates.
    """
    volume = max(1, int(spacetime_volume))
    return code_distance(
        physical_error_rate, total_failure_budget / volume, threshold
    )


def estimate_quantum_resources(
    bit_length: int,
    *,
    physical_error_rate: float = 1e-3,
    target_logical_error_rate: float = 1e-12,
    toffoli_cycles_per_d: float = 5.5,
    distance_mode: str = "per_gate",
    total_failure_budget: float = 1e-3,
) -> QuantumResourceEstimate:
    """Estimate quantum resources and wall-clock runtimes for Shor's algorithm.

    Parameters
    ----------
    bit_length:
        Bit length of the integer to factor.
    physical_error_rate:
        Physical gate/measurement error rate (must be below ``~1e-2``).
    target_logical_error_rate:
        Per-gate logical error target for ``distance_mode="per_gate"``
        (default ``1e-12``).
    toffoli_cycles_per_d:
        Surface-code cycles per logical Toffoli, in units of ``d``, for the
        15-to-1 magic-state distillation protocol (``~5.5d``, default).
        This is the *sequential* (single-factory) Toffoli time.  In the
        depth-limited (many-factory) regime the critical path instead costs
        one code cycle per Toffoli layer plus a one-time ``5.5d`` pipeline
        fill.
    distance_mode:
        ``"per_gate"`` (default; backward-compatible convention) or
        ``"total_failure"`` (derive ``d`` from ``total_failure_budget``
        spread over the full gate count).
    total_failure_budget:
        Whole-circuit failure probability budget, used only when
        ``distance_mode="total_failure"``.
    """
    if bit_length < 1:
        raise ValueError("bit_length must be positive")

    b = bit_length

    # Qubit model (register only — see module docstring caveats).
    logical_qubits = 2 * b + max(1, math.ceil(math.log2(max(b, 2))))

    # Gate counts.
    mod_exp_gates = b ** 3
    qft_gates = b ** 2
    total_gates = mod_exp_gates + qft_gates

    # Circuit depth: O(b²) Toffoli layers with carry-lookahead parallelism.
    # The 2b controlled modular multiplications each have depth ~4b, giving
    # 2b × 4b = 8b² layers total.
    circuit_depth_toffoli = 8 * b * b

    if distance_mode == "per_gate":
        distance = code_distance(physical_error_rate, target_logical_error_rate)
    elif distance_mode == "total_failure":
        distance = code_distance_total_failure(
            physical_error_rate, total_failure_budget, total_gates
        )
    else:
        raise ValueError(f"unknown distance_mode: {distance_mode!r}")

    physical_per_logical = 2 * distance * distance
    physical_qubits = logical_qubits * physical_per_logical

    # Time per logical Toffoli in the *sequential* regime:
    # one 15-to-1 distillation takes ~5.5d surface-code cycles.
    toffoli_cycles = toffoli_cycles_per_d * distance

    # Per-platform wall-clock estimates.
    platform_timings: Dict[str, PlatformTiming] = {}
    for pname, cycle_us in PLATFORMS.items():
        toffoli_time_us = toffoli_cycles * cycle_us
        # Depth-limited (many parallel T-factories): a distilled T is
        # available every code cycle, so the critical path is one code cycle
        # per Toffoli layer, plus the one-time distillation pipeline fill
        # (5.5d cycles).  Do NOT use toffoli_time_us here — that would
        # double-count distillation.
        time_depth_s = (circuit_depth_toffoli + toffoli_cycles) * cycle_us * 1e-6
        # Sequential (single T-factory): every Toffoli waits 5.5d cycles.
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


# ---------------------------------------------------------------------------
# Published / parametric profile comparison
# ---------------------------------------------------------------------------


def _rsa_textbook_logical(b: int) -> int:
    """Textbook Shor factoring register: 2b counting + O(log b) spare."""
    return 2 * b + max(1, math.ceil(math.log2(max(b, 2))))


def _rsa_textbook_gates(b: int) -> float:
    """Plain (unwindowed) modular-exponentiation b³ + QFT b² Toffoli."""
    return float(b ** 3 + b ** 2)


def _rsa_textbook_depth(b: int) -> int:
    return 8 * b * b


def _ecdlp_textbook_logical(b: int) -> int:
    """Textbook *register* accounting for Shor ECDLP on a prime field ~2**b.

    2b  counting register (phase estimation over the b-bit group order)
    + 2b affine point register (x, y in F_p, each b bits)
    + 3b field-element workspace for reversible field multiplications used
         by the controlled point addition
    = 7b logical qubits, register + workspace only (no factories).

    This is a deliberately un-optimised textbook count: published
    space-efficient constructions reach ~3b + O(log b) total logical qubits
    (see the ``luo_2026`` profile).
    """
    return 7 * b


@dataclass(frozen=True)
class ResourceProfile:
    """A named resource estimate: parametric (this repo) or published.

    ``kind == "parametric"`` profiles carry the qubit/gate/depth functions;
    ``kind == "published"`` profiles carry published numbers anchored at
    ``reference_bits`` and optionally formula functions for extrapolation.
    ``complete_circuit`` marks whether the qubit and gate counts cover a
    full reversible circuit (published) or only register/heuristic terms
    (parametric).
    """

    name: str
    domain: str                       # "rsa_factoring" | "ecdlp"
    kind: str                         # "parametric" | "published"
    complete_circuit: bool
    source: str
    description: str
    logical_qubits_fn: Optional[Callable[[int], int]] = None
    toffoli_gates_fn: Optional[Callable[[int], float]] = None
    circuit_depth_fn: Optional[Callable[[int], int]] = None
    reference_bits: Optional[int] = None
    published_logical: Optional[int] = None
    published_toffoli: Optional[float] = None
    published_physical: Optional[int] = None
    published_time_note: Optional[str] = None
    formula_note: Optional[str] = None
    bounds_prefix: str = ""            # display prefix for published bounds ("<")


def _luo_2026_logical(b: int) -> int:
    """Luo et al. 2026: 3n + 6 floor(log2 n) + O(1).

    The O(1) constant (19) is calibrated so the formula reproduces the
    published 835 logical qubits at n = 256; extrapolating it to other n is
    an approximation.
    """
    return 3 * b + 6 * int(math.floor(math.log2(b))) + 19


def _luo_2026_gates(b: int) -> float:
    """Luo et al. 2026 leading term: 1056 n^3 / log2(n) (+ O(n^2), excluded)."""
    return 1056.0 * b ** 3 / math.log2(b)


PROFILES: Dict[str, ResourceProfile] = {
    "rsa_textbook": ResourceProfile(
        name="rsa_textbook",
        domain="rsa_factoring",
        kind="parametric",
        complete_circuit=False,
        source="this repo (shor_sim.quantum, parametric)",
        description=(
            "Textbook Shor factoring: 2b+log2(b) logical (register only), "
            "b^3+b^2 Toffoli (unwindowed), depth 8b^2."
        ),
        logical_qubits_fn=_rsa_textbook_logical,
        toffoli_gates_fn=_rsa_textbook_gates,
        circuit_depth_fn=_rsa_textbook_depth,
    ),
    "ecdlp_textbook": ResourceProfile(
        name="ecdlp_textbook",
        domain="ecdlp",
        kind="parametric",
        complete_circuit=False,
        source="this repo (shor_sim.quantum, parametric register accounting)",
        description=(
            "Shor ECDLP register accounting: 2b counting + 2b affine point "
            "+ 3b field workspace = 7b logical. No gate model — pair with "
            "published profiles for Toffoli counts."
        ),
        logical_qubits_fn=_ecdlp_textbook_logical,
    ),
    "babbush_2026_lowq": ResourceProfile(
        name="babbush_2026_lowq",
        domain="ecdlp",
        kind="published",
        complete_circuit=True,
        source="Babbush et al. 2026, arXiv:2603.28846",
        description=(
            "256-bit ECDLP option 1: <1200 logical / <90M Toffoli; minutes on "
            "superconducting (p_phys=1e-3, planar) with <500K physical qubits."
        ),
        reference_bits=256,
        published_logical=1200,
        published_toffoli=90_000_000.0,
        published_physical=500_000,
        published_time_note="minutes (paper abstract)",
        bounds_prefix="<",
        formula_note="values are strict upper bounds ('<'); 256-bit anchor only",
    ),
    "babbush_2026_lowg": ResourceProfile(
        name="babbush_2026_lowg",
        domain="ecdlp",
        kind="published",
        complete_circuit=True,
        source="Babbush et al. 2026, arXiv:2603.28846",
        description=(
            "256-bit ECDLP option 2: <1450 logical / <70M Toffoli (more "
            "qubits, fewer gates); <500K physical, minutes."
        ),
        reference_bits=256,
        published_logical=1450,
        published_toffoli=70_000_000.0,
        published_physical=500_000,
        published_time_note="minutes (paper abstract)",
        bounds_prefix="<",
        formula_note="values are strict upper bounds ('<'); 256-bit anchor only",
    ),
    "chevignard_2026": ResourceProfile(
        name="chevignard_2026",
        domain="ecdlp",
        kind="published",
        complete_circuit=True,
        source="Chevignard et al., EUROCRYPT 2026 (as cited in arXiv:2607.13816)",
        description="256-bit ECDLP: 1098 logical qubits.",
        reference_bits=256,
        published_logical=1098,
        formula_note="gate count not quoted here; 256-bit anchor only",
    ),
    "luo_2026": ResourceProfile(
        name="luo_2026",
        domain="ecdlp",
        kind="published",
        complete_circuit=True,
        source="Luo et al. 2026, arXiv:2607.13816 (v3)",
        description=(
            "Space-efficient complete Shor ECDLP: 3n+6 floor(log2 n)+O(1) "
            "logical qubits, 1056 n^3/log2(n)+O(n^2) Toffoli; 835 logical at "
            "n=256. Minimizes space, not gates."
        ),
        logical_qubits_fn=_luo_2026_logical,
        toffoli_gates_fn=_luo_2026_gates,
        reference_bits=256,
        published_logical=835,
        published_toffoli=1056.0 * 256 ** 3 / math.log2(256),
        formula_note=(
            "O(1)=19 qubit constant and O(n^2) gate term calibrated/excluded "
            "at n=256; formula extrapolation elsewhere is approximate"
        ),
    ),
}


@dataclass(frozen=True)
class ProfileEstimate:
    """Normalized resource estimate for one profile at one bit length."""

    profile: ResourceProfile
    bit_length: int
    logical_qubits: Optional[int]
    logical_note: str
    toffoli_gates: Optional[float]
    toffoli_note: str
    physical_qubits: Optional[int]
    physical_basis: str
    code_distance: Optional[int]
    time_parallel_s: Optional[float]
    time_sequential_s: Optional[float]
    time_note: str
    notes: str


def _fmt_count(value: Optional[float]) -> str:
    if value is None:
        return "—"
    if value >= 1e9:
        num = f"{value / 1e9:.2f}".removesuffix("0").removesuffix(".")
        return f"{num}B"
    if value >= 1e6:
        num = f"{value / 1e6:.1f}".removesuffix("0").removesuffix(".")
        return f"{num}M"
    if value >= 1e3:
        num = f"{value / 1e3:.1f}".removesuffix("0").removesuffix(".")
        return f"{num}K"
    return f"{value:.0f}"


def estimate_profile(
    profile: ResourceProfile,
    bit_length: int,
    *,
    physical_error_rate: float = 1e-3,
    target_logical_error_rate: float = 1e-12,
    toffoli_cycles_per_d: float = 5.5,
    cycle_time_us: float = 1.0,
) -> ProfileEstimate:
    """Evaluate one profile at ``bit_length`` under stated assumptions.

    Parametric profiles get code distance, data-only physical qubits, and
    the two timing regimes computed from the closed-form model (fast-clock
    platform at ``cycle_time_us``).  Published profiles report their own
    (complete-circuit) numbers and times; the parametric timing model is
    *not* applied to them.
    """
    if bit_length < 1:
        raise ValueError("bit_length must be positive")
    b = bit_length
    notes: list[str] = []

    if profile.kind == "parametric":
        if profile.logical_qubits_fn is None:
            raise ValueError(f"profile {profile.name!r} has no qubit model")
        logical = profile.logical_qubits_fn(b)
        logical_note = f"{logical:,} (register{'+workspace' if profile.name == 'ecdlp_textbook' else ' only'})"
        gates = (
            profile.toffoli_gates_fn(b) if profile.toffoli_gates_fn else None
        )
        depth = (
            profile.circuit_depth_fn(b) if profile.circuit_depth_fn else None
        )
        distance = code_distance(
            physical_error_rate, target_logical_error_rate
        )
        physical = logical * 2 * distance * distance
        physical_basis = (
            f"data patches only (2d²/logical, d={distance}; "
            "factories/routing excluded)"
        )
        toffoli_cycles = toffoli_cycles_per_d * distance
        if depth is not None and gates is not None:
            time_par = (depth + toffoli_cycles) * cycle_time_us * 1e-6
            time_seq = gates * toffoli_cycles * cycle_time_us * 1e-6
            time_note = (
                f"{_fmt_time(time_par)} cycle-limited parallel / "
                f"{_fmt_time(time_seq)} single-factory, @ {cycle_time_us:g}µs"
            )
        else:
            time_par = None
            time_seq = None
            time_note = "no gate model (register accounting only)"
            notes.append("gate count not derived; use published profiles for gates")
        return ProfileEstimate(
            profile=profile,
            bit_length=b,
            logical_qubits=logical,
            logical_note=logical_note,
            toffoli_gates=gates,
            toffoli_note=(
                f"{_fmt_count(gates)} (parametric, unwindowed)"
                if gates is not None
                else "—"
            ),
            physical_qubits=physical,
            physical_basis=physical_basis,
            code_distance=distance,
            time_parallel_s=time_par,
            time_sequential_s=time_seq,
            time_note=time_note,
            notes="; ".join(notes) or "parametric model",
        )

    # Published profile.
    if profile.logical_qubits_fn is not None:
        logical = profile.logical_qubits_fn(b)
        if b == profile.reference_bits:
            logical_note = f"{logical:,}"
        else:
            logical_note = f"{logical:,} (formula)"
            notes.append("formula extrapolation from the 256-bit anchor")
    elif (
        profile.published_logical is not None
        and b == profile.reference_bits
    ):
        logical = profile.published_logical
        logical_note = f"{profile.bounds_prefix}{logical:,}"
    else:
        logical = None
        logical_note = f"anchored at {profile.reference_bits} bits only"

    if profile.toffoli_gates_fn is not None:
        gates = profile.toffoli_gates_fn(b)
        toffoli_note = f"~{_fmt_count(gates)} (leading term)"
    elif (
        profile.published_toffoli is not None
        and b == profile.reference_bits
    ):
        gates = profile.published_toffoli
        toffoli_note = f"{profile.bounds_prefix}{_fmt_count(gates)}"
    else:
        gates = None
        toffoli_note = "—"

    if profile.published_physical is not None and b == profile.reference_bits:
        physical = profile.published_physical
        physical_basis = "architectural (paper, incl. factories)"
    else:
        physical = None
        physical_basis = "—"

    time_par = None
    time_seq = None
    time_note = profile.published_time_note or "not stated"

    if profile.formula_note:
        notes.append(profile.formula_note)
    return ProfileEstimate(
        profile=profile,
        bit_length=b,
        logical_qubits=logical,
        logical_note=logical_note,
        toffoli_gates=gates,
        toffoli_note=toffoli_note,
        physical_qubits=physical,
        physical_basis=physical_basis,
        code_distance=None,
        time_parallel_s=time_par,
        time_sequential_s=time_seq,
        time_note=time_note,
        notes="; ".join(notes) or "published complete circuit",
    )


def compare_profiles(
    bit_length: int,
    *,
    names: Optional[list[str]] = None,
    physical_error_rate: float = 1e-3,
    target_logical_error_rate: float = 1e-12,
) -> list[ProfileEstimate]:
    """Compare registered profiles (parametric + published) at one bit length."""
    if names is None:
        names = list(PROFILES)
    unknown = [n for n in names if n not in PROFILES]
    if unknown:
        raise ValueError(f"unknown profiles: {unknown}; known: {sorted(PROFILES)}")
    return [
        estimate_profile(
            PROFILES[name],
            bit_length,
            physical_error_rate=physical_error_rate,
            target_logical_error_rate=target_logical_error_rate,
        )
        for name in names
    ]
