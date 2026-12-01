"""secp256k1 ECDSA discrete-log simulation with the self-improving loop.

This is a simulation, not a real quantum computer.  It models the process of
recovering a private key ``d`` from ``Q = d*G`` on the secp256k1 curve, where
each "trial" represents one run of an oracle (classical or quantum) that has a
method-dependent probability of recovering ``d``.  The same adaptive loop from
:mod:`shor_sim.loop` is reused to tune the trial count and method selection,
against a target success probability.
"""

from __future__ import annotations

import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Sequence

from .analysis import AnalysisResult, analyse, ewma
from .empirical import EmpiricalRecord
from .improvement import ImprovementResult, MethodStats, improve_parameters
from .loop import adaptive_bit_step, Parameters as _ShorParameters
from .quantum import QuantumResourceEstimate, estimate_quantum_resources


# secp256k1 constants and arithmetic (vendored from kangaroo_solver/secp256k1.py).
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
_GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
G = (_GX, _GY)


def _mod_inv(a: int, m: int = P) -> int:
    return pow(a, -1, m)


def _point_add(
    a: tuple[int, int] | None, b: tuple[int, int] | None
) -> tuple[int, int] | None:
    if a is None:
        return b
    if b is None:
        return a
    x1, y1 = a
    x2, y2 = b
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if a != b:
        lam = ((y2 - y1) * _mod_inv(x2 - x1)) % P
    else:
        lam = ((3 * x1 * x1) * _mod_inv(2 * y1)) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)


def _scalar_mul(k: int, point: tuple[int, int] = G) -> tuple[int, int] | None:
    k %= N
    if k == 0:
        return None
    result: tuple[int, int] | None = None
    addend = point
    while k:
        if k & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        k >>= 1
    return result


def _point_compress(point: tuple[int, int]) -> str:
    x, y = point
    prefix = "02" if y % 2 == 0 else "03"
    return prefix + format(x, "064x")


def _point_decompress(pub_hex: str) -> tuple[int, int]:
    pub = pub_hex.lower().removeprefix("0x")
    prefix = pub[:2]
    x = int(pub[2:66], 16)
    xsq = (pow(x, 3, P) + 7) % P
    y = pow(xsq, (P + 1) // 4, P)
    if (y % 2 == 0) != (prefix == "02"):
        y = (-y) % P
    return (x, y)


def verify_private_key(d: int, public_key: str) -> bool:
    """Return True when ``d`` produces ``public_key`` on secp256k1."""
    q = _scalar_mul(d)
    return q is not None and _point_compress(q).lower() == public_key.lower()


def _point_neg(point: tuple[int, int] | None) -> tuple[int, int] | None:
    if point is None:
        return None
    x, y = point
    return (x, (-y) % P)


def _point_sub(
    a: tuple[int, int] | None, b: tuple[int, int] | None
) -> tuple[int, int] | None:
    return _point_add(a, _point_neg(b))


def recover_private_key_bsgs(public_key: str, bits: int) -> int | None:
    """Recover ``d`` from ``Q = dG`` for the bounded interval ``1 <= d < 2**bits``.

    This is a real classical baby-step/giant-step discrete-log solver for small
    test ranges. It is intentionally bounded; using it at Bitcoin-sized 256-bit
    ranges would require infeasible memory and time.
    """
    if bits < 1:
        return None
    upper = min((1 << bits) - 1, N - 1)
    q = _point_decompress(public_key)
    m = math.isqrt(upper) + 1

    baby: dict[tuple[int, int] | None, int] = {}
    acc: tuple[int, int] | None = None
    for j in range(m):
        baby.setdefault(acc, j)
        acc = _point_add(acc, G)

    giant_step = _scalar_mul(m)
    gamma: tuple[int, int] | None = q
    for i in range(m + 1):
        j = baby.get(gamma)
        if j is not None:
            candidate = i * m + j
            if 1 <= candidate <= upper and verify_private_key(candidate, public_key):
                return candidate
        gamma = _point_sub(gamma, giant_step)
    return None


@dataclass(frozen=True)
class MethodProfile:
    """Per-method simulation profile for the discrete-log oracle."""

    name: str
    base_time_ms: float = 1.0
    time_exponent: float = 1.0
    max_bits: int = 256
    base_p: float = 0.99
    p_decay: float = 0.0  # per-bit success degradation
    exact_max_bits: int = 0  # run a real bounded solver up to this size

    def p_success(self, bits: int, rng: random.Random) -> float:
        """Return the probability that one oracle call recovers the key."""
        if bits > self.max_bits:
            return 0.0
        p = self.base_p - self.p_decay * max(0, bits)
        # Add a tiny method-dependent noise floor so UCB has something to learn.
        noise = rng.random() * 0.02
        return min(0.999, max(0.0, p + noise))

    def trial_time_s(self, bits: int, rng: random.Random) -> float:
        """Return elapsed time for one oracle call, in seconds."""
        base = self.base_time_ms * (bits ** self.time_exponent) / 1000.0
        noise = 0.8 + rng.random() * 0.4  # +/- 20%
        return max(1e-6, base * noise)


DEFAULT_METHOD_PROFILES: dict[str, MethodProfile] = {
    # Quantum Shor on ECDLP: very reliable up to 256-bit keys but expensive per
    # call.  It is only the right choice once the cheaper classical methods
    # become infeasible.
    "shor": MethodProfile(
        "shor",
        base_time_ms=5.0,
        time_exponent=2.0,
        max_bits=256,
        base_p=0.99,
        p_decay=0.0003,
    ),
    # Hybrid quantum/classical: mid-range, faster than Shor, still reliable for
    # moderate key sizes.
    "hybrid": MethodProfile(
        "hybrid",
        base_time_ms=2.0,
        time_exponent=1.8,
        max_bits=180,
        base_p=0.99,
        p_decay=0.0006,
    ),
    # Pollard's kangaroo: the fastest practical method for small-to-medium
    # ECDLP instances, but it breaks down as the key size approaches 90 bits.
    "kangaroo": MethodProfile(
        "kangaroo",
        base_time_ms=12.0,
        time_exponent=1.3,
        max_bits=90,
        base_p=0.99,
        p_decay=0.0010,
        exact_max_bits=28,
    ),
    # Baby-step/giant-step: extremely fast for very small keys, tops out near
    # 55 bits.
    "bsgs": MethodProfile(
        "bsgs",
        base_time_ms=10.0,
        time_exponent=1.2,
        max_bits=55,
        base_p=0.99,
        p_decay=0.0018,
        exact_max_bits=24,
    ),
}


ECDSA_CANDIDATES = tuple(DEFAULT_METHOD_PROFILES)


def _as_rng(rng: random.Random | int | None) -> random.Random:
    if isinstance(rng, random.Random):
        return rng
    return random.Random(rng)


def generate_keypair(bits: int, rng: random.Random | int | None) -> tuple[int, str]:
    """Generate a random secp256k1 keypair with ``bits`` of private key size."""
    r = _as_rng(rng)
    max_val = min((1 << bits) - 1, N - 1)
    d = r.randint(1, max_val)
    q = _scalar_mul(d)
    if q is None:  # pragma: no cover - d=0 impossible because min=1
        raise RuntimeError("degenerate private key produced the point at infinity")
    return d, _point_compress(q)


def simulate_trial(
    public_key: str,
    private_key: int,
    method: str,
    bits: int,
    rng: random.Random | int | None,
    profiles: dict[str, MethodProfile] | None = None,
) -> tuple[bool, float, float]:
    """Run one discrete-log oracle trial and return (success, elapsed_s, order)."""
    r = _as_rng(rng)
    profile = (profiles or DEFAULT_METHOD_PROFILES)[method]
    if profile.exact_max_bits and bits <= profile.exact_max_bits:
        start = time.perf_counter()
        recovered = recover_private_key_bsgs(public_key, bits)
        elapsed = time.perf_counter() - start
        return recovered == private_key, elapsed, float(bits)

    p = profile.p_success(bits, r)
    elapsed = profile.trial_time_s(bits, r)
    # The oracle either recovers ``d`` or not.
    success = r.random() < p
    # ``order`` here is used by the order-step logic as the observed difficulty
    # (bit length).  It is *not* the group order of the public key.
    return success, elapsed, float(bits)


def _make_empirical_records(
    public_key: str,
    private_key: int,
    method: str,
    bits: int,
    trials: int,
    rng: random.Random,
    profiles: dict[str, MethodProfile] | None = None,
) -> list[EmpiricalRecord]:
    records: list[EmpiricalRecord] = []
    for _ in range(trials):
        success, elapsed, order = simulate_trial(
            public_key, private_key, method, bits, rng, profiles
        )
        records.append(
            EmpiricalRecord(
                n=bits,
                success=success,
                elapsed=elapsed,
                order=int(order),
                classical_shortcut=False,
                reason="ecdsa_discrete_log",
            )
        )
    return records


@dataclass
class EcdsaParameters:
    """Mutable operating parameters for the ECDSA discrete-log loop."""

    trials: int = 30
    method: str = "shor"
    max_nonce_bits: int | None = None


@dataclass
class EcdsaGenerationRecord:
    """Summary of one ECDSA self-improvement generation."""

    generation: int
    bit_length: int
    public_key: str
    trials: int
    analysis: AnalysisResult
    improvement: ImprovementResult
    quantum: QuantumResourceEstimate
    wall_time_s: float = 0.0
    method: str = "shor"
    bit_step: int = 1
    converged: bool = False


def self_improving_ecdsa(
    initial_bit_length: int = 30,
    *,
    p_target: float = 0.92,
    max_gens: int = 20,
    max_bit: int = 128,
    empirical_passes: int = 8,
    suite_window: int = 3,
    seed: int | None = None,
    verbose: bool = False,
    initial_trials: int = 30,
    method: str = "bsgs",
    success_margin: float = 0.98,
    high_runtime_threshold: float = 0.05,
    min_trials: int = 1,
    max_trials: int = 100_000,
    relax_factor: float = 0.9,
    tune_methods: bool = False,
    candidate_methods: Sequence[str] | None = None,
    method_policy: str = "greedy",
    ucb_c: float = math.sqrt(2),
    smooth_p_hat: bool = True,
    p_hat_alpha: float = 0.5,
    early_stop: bool = False,
    patience: int = 3,
    stability_tol: float = 0.01,
    adaptive_ramp: bool = True,
    max_bit_step: int = 4,
    ramp_time_threshold: float = 0.05,
    on_generation: Callable[[EcdsaGenerationRecord], None] | None = None,
    method_profiles: dict[str, MethodProfile] | None = None,
) -> tuple[list[EcdsaGenerationRecord], EcdsaParameters]:
    """Run an adaptive self-improving secp256k1 discrete-log simulation.

    The algorithm is the same as :func:`shor_sim.loop.self_improving_shor`, but
    the integer-factorisation test-suite is replaced by a secp256k1 keypair
    test-suite and each trial is a simulated discrete-log oracle call.
    """
    rng = random.Random(seed)
    profiles = method_profiles or DEFAULT_METHOD_PROFILES
    if method not in profiles:
        raise ValueError(f"unknown ECDSA method: {method!r}")
    if candidate_methods:
        methods = list(candidate_methods)
    elif tune_methods:
        methods = list(ECDSA_CANDIDATES)
    else:
        methods = [method]
    methods = [m for m in methods if m in profiles]
    if not methods:
        raise ValueError("no valid ECDSA methods selected")
    if method not in methods:
        methods.append(method)

    params = EcdsaParameters(
        trials=max(1, initial_trials),
        method=method if not tune_methods else methods[0],
    )
    method_stats: dict[str, MethodStats] = {}
    current_bit = max(1, initial_bit_length)
    suite: deque[tuple[int, str, int]] = deque(maxlen=max(1, suite_window))
    history: list[EcdsaGenerationRecord] = []
    stable_gens = 0
    bit_step = 1

    for gen in range(1, max_gens + 1):
        if history:
            bit_step = (
                adaptive_bit_step(
                    history[-1].analysis.mean_time,
                    threshold=ramp_time_threshold,
                    max_step=max_bit_step,
                )
                if adaptive_ramp
                else 1
            )
        current_bit = min(max_bit, current_bit + bit_step)
        d, pub = generate_keypair(current_bit, rng)
        suite.append((current_bit, pub, d))

        test_suite = list(suite)
        while len(test_suite) < empirical_passes:
            d2, pub2 = generate_keypair(current_bit, rng)
            test_suite.append((current_bit, pub2, d2))

        run_method = params.method
        t0 = time.perf_counter()
        all_records: list[EmpiricalRecord] = []
        for bits_i, pub_i, d_i in test_suite:
            all_records.extend(
                _make_empirical_records(
                    pub_i, d_i, run_method, bits_i, params.trials, rng, profiles
                )
            )
        wall_time_s = time.perf_counter() - t0

        prior = (
            ewma([r.analysis.raw_p_hat for r in history], p_hat_alpha)
            if smooth_p_hat and history
            else None
        )
        analysis = analyse(all_records, p_target=p_target, prior_p_hat=prior, alpha=p_hat_alpha)
        method_stats[run_method] = method_stats.get(
            run_method, MethodStats(run_method)
        ).updated(analysis.mean_time, analysis.p_hat, alpha=p_hat_alpha)
        improvement = improve_parameters(
            params.trials,
            analysis,
            success_margin=success_margin,
            high_runtime_threshold=high_runtime_threshold,
            min_trials=min_trials,
            max_trials=max_trials,
            relax_factor=relax_factor,
            current_method=run_method,
            method_stats=method_stats,
            candidate_methods=methods,
            method_policy=method_policy,
            ucb_c=ucb_c,
            current_max_order_steps=params.max_nonce_bits,
            mean_order=analysis.mean_order,
            tune_order_steps=False,
        )
        params.trials = improvement.new_trials
        params.method = improvement.new_method

        quantum = estimate_quantum_resources(current_bit)

        previous = history[-1] if history else None
        stable = (
            previous is not None
            and improvement.delta == 0
            and improvement.new_method == previous.method
            and abs(analysis.p_hat - previous.analysis.p_hat) <= stability_tol
        )
        stable_gens = stable_gens + 1 if stable else 0
        converged = early_stop and stable_gens >= max(1, patience)

        record = EcdsaGenerationRecord(
            generation=gen,
            bit_length=current_bit,
            public_key=pub,
            trials=params.trials,
            analysis=analysis,
            improvement=improvement,
            quantum=quantum,
            wall_time_s=wall_time_s,
            method=run_method,
            bit_step=bit_step,
            converged=converged,
        )
        history.append(record)
        if on_generation is not None:
            on_generation(record)

        if verbose:
            aggregate = 1.0 - (1.0 - analysis.p_hat) ** improvement.old_trials
            cumulative = sum(r.wall_time_s for r in history) + wall_time_s
            print(
                f"gen {gen:>2} | bits {current_bit:>3} | pub={pub[:16]}... | "
                f"step +{bit_step} | trials {improvement.old_trials}->{params.trials} | "
                f"agg {aggregate:.3f} | p_hat {analysis.p_hat:.3f} | "
                f"opt {analysis.optimal_trials} | t/trial {analysis.mean_time*1e3:.2f}ms | "
                f"wall {wall_time_s:.3f}s | cum {cumulative:.3f}s | "
                f"method {run_method}->{improvement.new_method} | "
                f"qubits {quantum.logical_qubits}"
            )

        if converged:
            if verbose:
                print(
                    f"converged after {gen} generations "
                    f"({stable_gens} stable generations)"
                )
            break

    return history, params
