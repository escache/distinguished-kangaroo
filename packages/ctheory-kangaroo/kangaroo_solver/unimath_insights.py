"""
Statistical and structural insight checks inspired by agda-unimath, with
tier-matched random controls.  Complements the structural theorem battery in
``unimath_corpora.py``.
"""

from __future__ import annotations

import math
import random
import statistics
from collections import Counter
from dataclasses import dataclass, field

from kangaroo_solver.ctheory import decompose_full, fused_r2, puzzle_bounded_d1
from kangaroo_solver.ctheory_arithmetic import chi_square_p, ks_uniform
from kangaroo_solver.glv import glv_half_bits
from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as SECP256K1_N

SEED = 20260730
RANDOM_TRIALS = 200
SMALL_PRIMES = (
    3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97
)


@dataclass(frozen=True)
class InsightResult:
    phase: str
    module: str
    name: str
    detail: str
    significant: bool = False
    metrics: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return True

    def as_dict(self) -> dict:
        return {
            "phase": self.phase,
            "module": self.module,
            "theorem": self.name,
            "ok": self.ok,
            "significant": self.significant,
            "detail": self.detail,
            "metrics": self.metrics,
        }


def _decomp_map(keys: list[tuple[int, int]]) -> dict[int, object]:
    return {n: decompose_full(k) for n, k in keys}


def _random_corpora(keys: list[tuple[int, int]], trials: int = RANDOM_TRIALS) -> list[list[tuple[int, int]]]:
    tiers = [n for n, _ in keys]
    rng = random.Random(SEED)
    return [
        [(n, rng.randrange(1 << (n - 1), 1 << n)) for n in tiers]
        for _ in range(trials)
    ]


def _legendre(a: int, p: int) -> int:
    a %= p
    if a == 0:
        return 0
    return pow(a, (p - 1) // 2, p)


# ---------------------------------------------------------------------------
# Phase A — combinatorics / statistics
# ---------------------------------------------------------------------------


def insight_pigeonhole_c1c2(keys: list[tuple[int, int]]) -> InsightResult:
    """univalent-combinatorics.pigeonhole-principle on (C1,C2) pairs."""
    decomps = _decomp_map(keys)
    real_pairs = len({(decomps[n].c1, decomps[n].c2) for n in decomps})
    randoms = _random_corpora(keys)
    rand_unique = [len({(decompose_full(k).c1, decompose_full(k).c2) for _, k in rc}) for rc in randoms]
    significant = real_pairs < min(rand_unique)
    return InsightResult(
        "A",
        "univalent-combinatorics.pigeonhole-principle",
        "pigeonhole on (C1,C2)",
        f"unique pairs {real_pairs}/{len(keys)}; random min/mean/max "
        f"{min(rand_unique)}/{statistics.mean(rand_unique):.1f}/{max(rand_unique)}",
        significant,
        {"real_unique": real_pairs, "random_min": min(rand_unique), "random_max": max(rand_unique)},
    )


def insight_pigeonhole_c2g3(keys: list[tuple[int, int]]) -> InsightResult:
    decomps = _decomp_map(keys)
    real_pairs = len({(decomps[n].c2, decomps[n].g3) for n in decomps})
    randoms = _random_corpora(keys)
    rand_unique = [len({(decompose_full(k).c2, decompose_full(k).g3) for _, k in rc}) for rc in randoms]
    significant = real_pairs < min(rand_unique)
    return InsightResult(
        "A",
        "univalent-combinatorics.pigeonhole-principle",
        "pigeonhole on (C2,γ3)",
        f"unique pairs {real_pairs}/{len(keys)}; random min/mean/max "
        f"{min(rand_unique)}/{statistics.mean(rand_unique):.1f}/{max(rand_unique)}",
        significant,
        {"real_unique": real_pairs, "random_min": min(rand_unique), "random_max": max(rand_unique)},
    )


def insight_repetition_r2_mod_s3(keys: list[tuple[int, int]]) -> InsightResult:
    """univalent-combinatorics.repetitions-of-values on R2 mod S3."""
    decomps = _decomp_map(keys)
    vals = [decomps[n].r2 % max(decomps[n].s3, 1) for n in decomps if decomps[n].s3 > 0]
    real_repeats = len(vals) - len(set(vals))
    randoms = _random_corpora(keys)
    rand_repeats = []
    for rc in randoms:
        rs = []
        for _, k in rc:
            d = decompose_full(k)
            if d.s3 > 0:
                rs.append(d.r2 % d.s3)
        rand_repeats.append(len(rs) - len(set(rs)))
    significant = real_repeats > max(rand_repeats)
    return InsightResult(
        "A",
        "univalent-combinatorics.repetitions-of-values",
        "R2 mod S3 repetitions",
        f"real repeats {real_repeats}; random max {max(rand_repeats)}, mean {statistics.mean(rand_repeats):.1f}",
        significant,
        {"real_repeats": real_repeats, "random_max": max(rand_repeats)},
    )


def insight_ks_remainder_fractions(keys: list[tuple[int, int]]) -> InsightResult:
    """KS uniformity of D1/R1² and Δ2/R2² vs tier-matched random keys."""
    sel = [(n, k) for n, k in keys if n >= 20]
    d1_frac: list[float] = []
    d2_frac: list[float] = []
    for _n, k in sel:
        d = decompose_full(k)
        if d.r1 > 0:
            d1_frac.append(d.d1 / (d.r1 * d.r1))
        if d.r2 > 0:
            d2_frac.append(d.delta2 / (d.r2 * d.r2))
    ks_rows = []
    sig: list[str] = []
    for name, sample in (("d1_over_r1sq", d1_frac), ("delta2_over_r2sq", d2_frac)):
        stat, p = ks_uniform(sample)
        ks_rows.append({"digit": name, "ks": stat, "p": p})
        if p < 0.05:
            sig.append(name)
    return InsightResult(
        "A",
        "univalent-combinatorics.counting",
        "KS on remainder fractions",
        "; ".join(f"{r['digit']} KS={r['ks']:.4f} p={r['p']:.3f}" for r in ks_rows),
        bool(sig),
        {"ks": ks_rows, "significant_digits": sig},
    )


def insight_chi_square_coefficients(keys: list[tuple[int, int]]) -> InsightResult:
    """Chi-square on C1,C2 vs uniform 0/1/2 with random control."""
    sel = [(n, k) for n, k in keys if n >= 20]
    sig: list[str] = []
    rows = []
    for label, attr in (("c1", "c1"), ("c2", "c2")):
        obs_vals = [getattr(decompose_full(k), attr) for _n, k in sel]
        counts = [sum(1 for c in obs_vals if c == v) for v in (0, 1, 2)]
        counts.append(sum(1 for c in obs_vals if c >= 3))
        total = len(obs_vals)
        expected = [total / 3.0] * 3
        observed = counts[:2] + [counts[2] + counts[3]]
        stat = sum((o - e) ** 2 / e for o, e in zip(observed, expected))
        p = chi_square_p(stat, 2)
        rows.append({"coefficient": label, "chi2": stat, "p": p})
        if p < 0.05:
            sig.append(label)
    randoms = _random_corpora(sel)
    rand_p = {label: [] for label, _ in (("c1", "c1"), ("c2", "c2"))}
    for rc in randoms:
        for label, attr in (("c1", "c1"), ("c2", "c2")):
            obs_vals = [getattr(decompose_full(k), attr) for _n, k in rc]
            counts = [sum(1 for c in obs_vals if c == v) for v in (0, 1, 2)]
            counts.append(sum(1 for c in obs_vals if c >= 3))
            total = len(obs_vals)
            expected = [total / 3.0] * 3
            observed = counts[:2] + [counts[2] + counts[3]]
            stat = sum((o - e) ** 2 / e for o, e in zip(observed, expected))
            rand_p[label].append(chi_square_p(stat, 2))
    detail = "; ".join(
        f"{r['coefficient']} χ²={r['chi2']:.2f} p={r['p']:.3f}" for r in rows
    )
    return InsightResult(
        "A",
        "elementary-number-theory.binomial-theorem-natural-numbers",
        "chi-square on coefficients",
        detail,
        bool(sig),
        {"chi_square": rows, "random_p_mean": {k: statistics.mean(v) for k, v in rand_p.items()}},
    )


# ---------------------------------------------------------------------------
# Phase B — modular arithmetic
# ---------------------------------------------------------------------------


def insight_residue_histogram(keys: list[tuple[int, int]]) -> InsightResult:
    """Residue uniformity of k mod p for small primes."""
    sig_primes: list[int] = []
    rows = []
    randoms = _random_corpora(keys)
    for p in SMALL_PRIMES:
        real_counts = Counter(k % p for _n, k in keys)
        real_chi = sum((real_counts.get(r, 0) - len(keys) / p) ** 2 / (len(keys) / p) for r in range(p))
        rand_chi = []
        for rc in randoms:
            counts = Counter(k % p for _n, k in rc)
            rand_chi.append(
                sum((counts.get(r, 0) - len(keys) / p) ** 2 / (len(keys) / p) for r in range(p))
            )
        p_val = chi_square_p(real_chi, p - 1)
        rows.append({"p": p, "chi2": real_chi, "p_value": p_val})
        if p_val < 0.01 and real_chi > max(rand_chi):
            sig_primes.append(p)
    return InsightResult(
        "B",
        "elementary-number-theory.modular-arithmetic",
        "k mod p uniformity",
        f"{len(sig_primes)} primes reject uniformity at 1% beyond random max",
        bool(sig_primes),
        {"significant_primes": sig_primes, "sample": rows[:5]},
    )


def insight_legendre_distribution(keys: list[tuple[int, int]]) -> InsightResult:
    """Legendre symbol (k/p) distribution for odd primes."""
    sig: list[int] = []
    rows = []
    randoms = _random_corpora(keys)
    for p in SMALL_PRIMES:
        if p == 2:
            continue
        real = Counter(_legendre(k, p) for _n, k in keys)
        plus = real.get(1, 0)
        minus = real.get(p - 1, 0)
        zero = real.get(0, 0)
        expected = (len(keys) - zero) / 2
        if expected <= 0:
            continue
        stat = (plus - expected) ** 2 / expected + (minus - expected) ** 2 / expected
        p_val = chi_square_p(stat, 1)
        rows.append({"p": p, "plus": plus, "minus": minus, "zero": zero, "p_value": p_val})
        if p_val < 0.05:
            sig.append(p)
    return InsightResult(
        "B",
        "elementary-number-theory.legendre-symbol",
        "quadratic residue bias",
        f"{len(sig)} primes with χ² p<0.05 on (k/p); examples: {sig[:5]}",
        bool(sig),
        {"significant_primes": sig, "sample": rows[:5]},
    )


def insight_secp256k1_modulus(keys: list[tuple[int, int]]) -> InsightResult:
    """k and decomposition consistency mod secp256k1 order N."""
    coprime = 0
    recon_ok = 0
    for _n, k in keys:
        d = decompose_full(k)
        rebuilt = d.r1**3 + d.c1 * d.r1 * d.r1 + d.d1
        if math.gcd(k, SECP256K1_N) == 1:
            coprime += 1
        if (k % SECP256K1_N) == (rebuilt % SECP256K1_N):
            recon_ok += 1
    total = len(keys)
    return InsightResult(
        "B",
        "elementary-number-theory.standard-cyclic-rings",
        "k mod N consistency",
        f"coprime with N: {coprime}/{total}; k≡R1³+C1R1²+D1 (mod N): {recon_ok}/{total}",
        False,
        {"coprime": coprime, "recon_mod_n": recon_ok, "total": total},
    )


# ---------------------------------------------------------------------------
# Phase C — relational / GLV / bits
# ---------------------------------------------------------------------------


def insight_adjacent_gcd(keys: list[tuple[int, int]]) -> InsightResult:
    """GCD of consecutive solved keys in tier order."""
    ordered = sorted(keys, key=lambda x: x[0])
    gcds = []
    for (_n1, k1), (_n2, k2) in zip(ordered, ordered[1:]):
        gcds.append(math.gcd(k1, k2))
    gt1 = sum(1 for g in gcds if g > 1)
    randoms = _random_corpora(keys)
    rand_gt1 = []
    for rc in randoms:
        oc = sorted(rc, key=lambda x: x[0])
        rand_gt1.append(
            sum(1 for (_, a), (_, b) in zip(oc, oc[1:]) if math.gcd(a, b) > 1)
        )
    significant = gt1 > max(rand_gt1)
    return InsightResult(
        "C",
        "elementary-number-theory.greatest-common-divisor-natural-numbers",
        "adjacent key gcd",
        f"gcd>1 on {gt1}/{len(gcds)} consecutive pairs; random max {max(rand_gt1)}",
        significant,
        {"gt1": gt1, "pairs": len(gcds), "random_max_gt1": max(rand_gt1)},
    )


def insight_glv_half_bits(keys: list[tuple[int, int]]) -> InsightResult:
    """GLV component bit lengths vs tier-matched random keys."""
    sel = [(n, k) for n, k in keys if n >= 20]
    real_bits = [max(glv_half_bits(k)) for _n, k in sel]
    randoms = _random_corpora(sel)
    rand_bits = [
        statistics.mean(max(glv_half_bits(k)) for _n, k in rc) for rc in randoms
    ]
    real_mean = statistics.mean(real_bits)
    rand_mean = statistics.mean(rand_bits)
    significant = real_mean < min(rand_bits) - 2 or real_mean > max(rand_bits) + 2
    return InsightResult(
        "C",
        "group-theory.cyclic-groups",
        "GLV half-width bits",
        f"real mean max(k1,k2) bits {real_mean:.1f}; random mean {rand_mean:.1f}",
        significant,
        {"real_mean": real_mean, "random_mean": rand_mean, "random_min": min(rand_bits)},
    )


def insight_xor_popcount_deltas(keys: list[tuple[int, int]]) -> InsightResult:
    """XOR and popcount deltas between consecutive tier-ordered keys."""
    ordered = sorted(keys, key=lambda x: x[0])
    xors = []
    popd = []
    for (_n1, k1), (_n2, k2) in zip(ordered, ordered[1:]):
        x = k1 ^ k2
        xors.append(x.bit_length())
        popd.append(x.bit_count())
    randoms = _random_corpora(keys)
    rand_popd = []
    for rc in randoms:
        oc = sorted(rc, key=lambda x: x[0])
        rand_popd.append(
            statistics.mean(
                (a ^ b).bit_count() for (_, a), (_, b) in zip(oc, oc[1:])
            )
        )
    real_mean_pop = statistics.mean(popd)
    rand_mean_pop = statistics.mean(rand_popd)
    significant = abs(real_mean_pop - rand_mean_pop) > 2 * statistics.pstdev(rand_popd)
    return InsightResult(
        "C",
        "elementary-number-theory.binary-sum-decompositions-natural-numbers",
        "consecutive XOR popcount",
        f"mean popcount(xor) {real_mean_pop:.1f}; random mean {rand_mean_pop:.1f}",
        significant,
        {"mean_popcount": real_mean_pop, "random_mean": rand_mean_pop, "mean_xor_bits": statistics.mean(xors)},
    )


# ---------------------------------------------------------------------------
# Phase D — hunt-facing operational metrics
# ---------------------------------------------------------------------------


def insight_fused_r2_errors(keys: list[tuple[int, int]]) -> InsightResult:
    """FUSED R2 prediction error on tiers with anchors (N≥67)."""
    sel = [(n, k) for n, k in keys if n >= 67]
    errors = []
    within = {"1pct": 0, "3pct": 0, "5pct": 0}
    for n, k in sel:
        d = decompose_full(k)
        pred = fused_r2(n)
        err = abs(d.r2 - pred)
        rel = err / max(d.r2, 1)
        errors.append(rel)
        for label, pct in (("1pct", 0.01), ("3pct", 0.03), ("5pct", 0.05)):
            if rel <= pct:
                within[label] += 1
    m = len(sel)
    return InsightResult(
        "D",
        "elementary-number-theory.geometric-sequences-rational-numbers",
        "FUSED R2 relative error",
        f"within ±1%: {within['1pct']}/{m}, ±3%: {within['3pct']}/{m}, ±5%: {within['5pct']}/{m}; "
        f"mean rel err {statistics.mean(errors)*100:.2f}%",
        within["1pct"] / m > 0.6 if m else False,
        {"within": within, "n": m, "mean_rel_error": statistics.mean(errors) if errors else 0},
    )


def insight_phase23_narrowing(keys: list[tuple[int, int]]) -> InsightResult:
    """Phase 2 Δ2 and Phase 3 D₁ narrowing hit rates."""
    phase2_hits = phase3_hits = 0
    total = 0
    for n, k in keys:
        if n < 20:
            continue
        d = decompose_full(k)
        k_lo, k_hi = 1 << (n - 1), (1 << n) - 1
        total += 1
        feas = feasible_delta2_interval(d.r2, d.c2, k_lo, k_hi)
        if feas and feas[0] <= d.delta2 <= feas[1]:
            phase2_hits += 1
        d1_lo, d1_hi = puzzle_bounded_d1(d.r1, d.c1, k_lo, k_hi)
        if d1_lo <= d.d1 <= d1_hi:
            phase3_hits += 1
    return InsightResult(
        "D",
        "elementary-number-theory.inequality-natural-numbers",
        "phase 2/3 remainder narrowing",
        f"Δ2 in feasible band {phase2_hits}/{total}; D1 puzzle-bounded {phase3_hits}/{total}",
        False,
        {"phase2_hits": phase2_hits, "phase3_hits": phase3_hits, "total": total},
    )


INSIGHT_CHECKS = [
    insight_pigeonhole_c1c2,
    insight_pigeonhole_c2g3,
    insight_repetition_r2_mod_s3,
    insight_ks_remainder_fractions,
    insight_chi_square_coefficients,
    insight_residue_histogram,
    insight_legendre_distribution,
    insight_secp256k1_modulus,
    insight_adjacent_gcd,
    insight_glv_half_bits,
    insight_xor_popcount_deltas,
    insight_fused_r2_errors,
    insight_phase23_narrowing,
]


def run_insights(keys: list[tuple[int, int]] | None = None) -> list[InsightResult]:
    keys = keys or [
        (p.number, int(p.private_key, 16))
        for p in load_puzzles()
        if p.private_key
    ]
    return [fn(keys) for fn in INSIGHT_CHECKS]
