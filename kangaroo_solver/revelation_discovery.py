"""
Discover and rank revelation methods for the solved puzzle-key corpus.

A *revelation method* is any test that could expose non-random structure in how
the Bitcoin puzzle private keys were produced — as opposed to Tier-I structural
identities (C-Theory re-encoding) that hold for arbitrary integers.

Each method is scored against tier-matched random controls where applicable.
"""

from __future__ import annotations

import hashlib
import math
import random
import statistics
from dataclasses import dataclass, field
from typing import Callable

from kangaroo_solver.ctheory import TRAILING_138, decompose_full, fused_r2
from kangaroo_solver.ctheory_arithmetic import ks_uniform
from kangaroo_solver.glv import glv_half_bits
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import verify_private_key

SEED = 20260730
RANDOM_TRIALS = 100


@dataclass(frozen=True)
class RevelationMethod:
    """Catalog entry for one revelation approach."""

    id: str
    category: str
    name: str
    module: str
    description: str
    status: str  # tested | partial | untested
    runnable: bool = True


@dataclass
class RevelationResult:
    method_id: str
    signal_score: float  # 0..1, higher = stronger non-random signal
    significant: bool
    detail: str
    metrics: dict = field(default_factory=dict)
    recommendation: str = ""

    def as_dict(self) -> dict:
        return {
            "method_id": self.method_id,
            "signal_score": round(self.signal_score, 4),
            "significant": self.significant,
            "detail": self.detail,
            "metrics": self.metrics,
            "recommendation": self.recommendation,
        }


def corpus() -> list[tuple[int, int]]:
    return [
        (p.number, int(p.private_key, 16))
        for p in load_puzzles()
        if p.private_key
    ]


def _random_corpora(keys: list[tuple[int, int]], trials: int = RANDOM_TRIALS) -> list[list[tuple[int, int]]]:
    tiers = [n for n, _ in keys]
    rng = random.Random(SEED)
    return [
        [(n, rng.randrange(1 << (n - 1), 1 << n)) for n in tiers]
        for _ in range(trials)
    ]


# ---------------------------------------------------------------------------
# Method catalog
# ---------------------------------------------------------------------------

CATALOG: list[RevelationMethod] = [
    RevelationMethod(
        "weak_prng_generator",
        "generator",
        "Weak PRNG / vanity seed replay",
        "analyze_creator_generator.py, weak_entropy_families.py",
        "Replay broken PRNGs (Profanity, MT19937, masked KDF) against all pubkeys.",
        "partial",
    ),
    RevelationMethod(
        "hash_chain",
        "generator",
        "Hash-chain k_n = H(k_{n-1}) mod tier",
        "revelation_discovery",
        "Test whether each key is a digest of the previous solved key.",
        "untested",
    ),
    RevelationMethod(
        "affine_consecutive",
        "generator",
        "Affine map on consecutive keys",
        "revelation_discovery",
        "Fit k_j ≈ a·k_i + b across adjacent solved tiers.",
        "untested",
    ),
    RevelationMethod(
        "tier_position_bias",
        "statistical",
        "Tier fractional position clustering",
        "puzzle_research.py",
        "KS test on (k-lo)/(hi-lo) vs uniform — position in bit-range.",
        "tested",
    ),
    RevelationMethod(
        "unified_keyspace_transforms",
        "statistical",
        "18 deterministic bit transforms",
        "research/frameworks/unified_keyspace_framework_algorithm.py",
        "Entropy/compressibility of key trajectory vs null model.",
        "partial",
    ),
    RevelationMethod(
        "metadata_trailing",
        "metadata",
        "TRAILING / DP-gap ladder",
        "kangaroo_solver/dp_gap_decoder.py, scripts/investigate_trailing.py",
        "Hunt-artifact metadata correlates with puzzle tiers (not k itself).",
        "tested",
    ),
    RevelationMethod(
        "sparse_peel_tree",
        "auxiliary",
        "Sparse ORIG co-shift peel",
        "research/sparse_key_peel_tree.py",
        "Algebraic peel hits #1 and #6 only — not consecutive puzzle schedule.",
        "tested",
    ),
    RevelationMethod(
        "slot_loo_delta2",
        "ctheory",
        "LOO Δ₂ ratio narrowing",
        "backtest_all_keys_slots.py",
        "Leave-one-out Δ₂/R₂² hints vs true remainder (honest hunt metric).",
        "tested",
    ),
    RevelationMethod(
        "cross_key_masking",
        "statistical",
        "Shared prefix/suffix bit masks",
        "analyze_key_masking_hypothesis.py",
        "Common bit patterns across keys — falsified on corpus.",
        "tested",
    ),
    RevelationMethod(
        "sequence_autocorr",
        "statistical",
        "Lag-1 autocorrelation / Ljung-Box",
        "puzzle_research.py",
        "Tier-normalized key sequence vs independent uniform null.",
        "tested",
    ),
    RevelationMethod(
        "modular_residue_bias",
        "modular",
        "k mod p / Legendre bias",
        "kangaroo_solver/unimath_insights.py",
        "Small-prime residue and quadratic-residue histograms.",
        "tested",
    ),
    RevelationMethod(
        "glv_anomaly",
        "ecdlp",
        "GLV half-width bit lengths",
        "kangaroo_solver/glv.py",
        "Balanced λ-decomposition bit lengths vs random scalars.",
        "tested",
    ),
    RevelationMethod(
        "pubkey_bit_flip",
        "ecdlp",
        "Address-only bit-flip recovery",
        "hunt_bit_flip.py",
        "Structured flips on hash160 — for unsolved address-only puzzles.",
        "partial",
    ),
    RevelationMethod(
        "lattice_hnp",
        "ecdlp",
        "HNP / lattice on harvested signatures",
        "analyze_lattice_candidates.py",
        "Requires ≥8 signatures per wallet — not puzzle-corpus native.",
        "untested",
    ),
    RevelationMethod(
        "fused_r2_predictor",
        "ctheory",
        "FUSED R2 LOO prediction",
        "kangaroo_solver/ctheory.py, backtest_ctheory.py",
        "Cross-tier R2 extrapolation — ~54% within ±1% (weak).",
        "tested",
    ),
]


# ---------------------------------------------------------------------------
# Runnable probes
# ---------------------------------------------------------------------------


def probe_hash_chain(keys: list[tuple[int, int]]) -> RevelationResult:
    """k_n from SHA256(k_{n-1}) landing in tier n — require adjacent tiers only."""
    ordered = sorted(keys, key=lambda x: x[0])
    hits = 0
    trials = 0
    witnesses: list[dict] = []
    for (n1, k1), (n2, k2) in zip(ordered, ordered[1:]):
        if n2 < 20:
            continue  # tiny tiers produce chance hash-chain collisions
        lo, hi = 1 << (n2 - 1), (1 << n2) - 1
        for label, digest in (
            ("sha256", hashlib.sha256(k1.to_bytes(32, "big")).digest()),
            ("sha256_le", hashlib.sha256(k1.to_bytes(32, "little")).digest()),
        ):
            trials += 1
            cand = int.from_bytes(digest, "big") % (hi - lo + 1) + lo
            if cand == k2:
                hits += 1
                witnesses.append({"from": n1, "to": n2, "mode": label})
    expected_false = trials * 1e-6  # ~1/2^n2 per trial for random
    significant = hits > max(2, int(expected_false) + 2)
    score = min(1.0, hits / 3) if significant else hits / max(trials, 1)
    return RevelationResult(
        "hash_chain",
        score,
        significant,
        f"{hits}/{trials} adjacent hash-chain hits (expected ~0 by chance)",
        {"hits": hits, "trials": trials, "witnesses": witnesses[:5]},
        "Investigate witnesses; else deprioritize hash-chain model.",
    )


def probe_affine_consecutive(keys: list[tuple[int, int]]) -> RevelationResult:
    """Best-fit affine relation on consecutive keys (mod 2^256 sanity)."""
    ordered = sorted(keys, key=lambda x: x[0])
    residuals: list[float] = []
    for (n1, k1), (n2, k2) in zip(ordered, ordered[1:]):
        if k1 == 0:
            continue
        ratio = k2 / k1
        residuals.append(abs(ratio - round(ratio)))
    mean_res = statistics.mean(residuals) if residuals else 1.0
    randoms = _random_corpora(keys)
    rand_res = []
    for rc in randoms:
        oc = sorted(rc, key=lambda x: x[0])
        rr = []
        for (_, a), (_, b) in zip(oc, oc[1:]):
            if a:
                rr.append(abs(b / a - round(b / a)))
        if rr:
            rand_res.append(statistics.mean(rr))
    score = max(0.0, 1.0 - mean_res / max(statistics.mean(rand_res), 1e-9))
    significant = mean_res < min(rand_res) if rand_res else False
    return RevelationResult(
        "affine_consecutive",
        score * 0.1,
        significant,
        f"mean integer-ratio residual {mean_res:.4f}; random mean {statistics.mean(rand_res):.4f}",
        {"mean_residual": mean_res, "random_mean": statistics.mean(rand_res) if rand_res else None},
        "Low signal expected; integer ratios not near integers.",
    )


def probe_tier_position(keys: list[tuple[int, int]]) -> RevelationResult:
    """Fractional position within tier vs uniform."""
    positions = []
    for n, k in keys:
        lo, hi = 1 << (n - 1), (1 << n) - 1
        positions.append((k - lo) / (hi - lo + 1))
    stat, p = ks_uniform(positions)
    randoms = _random_corpora(keys)
    rand_p = []
    for rc in randoms:
        ps = []
        for n, k in rc:
            lo, hi = 1 << (n - 1), (1 << n) - 1
            ps.append((k - lo) / (hi - lo + 1))
        _, rp = ks_uniform(ps)
        rand_p.append(rp)
    significant = p < 0.05 and p < min(rand_p)
    score = max(0.0, (0.05 - p) / 0.05) if significant else 0.0
    return RevelationResult(
        "tier_position_bias",
        score,
        significant,
        f"KS={stat:.4f} p={p:.3f}; random p min={min(rand_p):.3f}",
        {"ks": stat, "p": p, "random_p_min": min(rand_p)},
        "Clustered tier positions would narrow kangaroo center.",
    )


def probe_metadata_trailing(keys: list[tuple[int, int]]) -> RevelationResult:
    """TRAILING_138 vs puzzle #135 and pubkey verification."""
    p135 = next((p for p in load_puzzles() if p.number == 135), None)
    metrics: dict = {"trailing_bits": TRAILING_138.bit_length()}
    score = 0.0
    detail_parts = []
    if p135 and p135.public_key:
        in_range = (1 << 134) <= TRAILING_138 < (1 << 135)
        is_k135 = verify_private_key(TRAILING_138, p135.public_key)
        metrics.update(in_range=in_range, trailing_is_k135=is_k135)
        detail_parts.append(f"TRAILING in #135 range: {in_range}")
        detail_parts.append(f"TRAILING is k135: {is_k135}")
        if in_range and not is_k135:
            score = 0.35
    d = decompose_full(TRAILING_138) if TRAILING_138 else None
    if d and p135:
        pred = fused_r2(135)
        err = abs(d.r2 - pred) / max(d.r2, 1)
        metrics["trailing_r2_err"] = err
        detail_parts.append(f"TRAILING R2 err vs FUSED: {err*100:.1f}%")
        if err < 0.03:
            score = max(score, 0.5)
    return RevelationResult(
        "metadata_trailing",
        score,
        score >= 0.3,
        "; ".join(detail_parts) or "no #135 metadata",
        metrics,
        "Metadata reveals hunt structure; use for prioritization not key recovery.",
    )


def probe_fused_r2(keys: list[tuple[int, int]]) -> RevelationResult:
    sel = [(n, k) for n, k in keys if n >= 67]
    within1 = within3 = 0
    errors = []
    for n, k in sel:
        d = decompose_full(k)
        pred = fused_r2(n)
        rel = abs(d.r2 - pred) / max(d.r2, 1)
        errors.append(rel)
        if rel <= 0.01:
            within1 += 1
        if rel <= 0.03:
            within3 += 1
    m = len(sel)
    rate1 = within1 / m if m else 0
    score = rate1
    return RevelationResult(
        "fused_r2_predictor",
        score,
        rate1 > 0.6,
        f"±1%: {within1}/{m}, ±3%: {within3}/{m}, mean err {statistics.mean(errors)*100:.2f}%",
        {"within_1pct": within1, "within_3pct": within3, "n": m},
        "Weak Tier-II prior only; k135 falsified TRAILING/FUSED priors.",
    )


def probe_glv(keys: list[tuple[int, int]]) -> RevelationResult:
    sel = [(n, k) for n, k in keys if n >= 20]
    real = [max(glv_half_bits(k)) for _n, k in sel]
    randoms = _random_corpora(sel)
    rand_means = [statistics.mean(max(glv_half_bits(k)) for _n, k in rc) for rc in randoms]
    delta = abs(statistics.mean(real) - statistics.mean(rand_means))
    significant = delta > 2
    return RevelationResult(
        "glv_anomaly",
        delta / 10,
        significant,
        f"mean GLV bits {statistics.mean(real):.1f} vs random {statistics.mean(rand_means):.1f}",
        {"real_mean": statistics.mean(real), "random_mean": statistics.mean(rand_means)},
        "No GLV shortcut unless components anomalously small.",
    )


def probe_weak_prng_sample(keys: list[tuple[int, int]], sample: int = 20_000) -> RevelationResult:
    """Sample MT19937 seeds: k = lo + PRNG(seed‖n) mod width; count multi-tier hits."""
    import random as pyrandom

    puzzles = sorted(
        [(p.number, int(p.private_key, 16), p.public_key) for p in load_puzzles() if p.private_key and p.public_key],
        key=lambda x: x[0],
    )
    if not puzzles:
        return RevelationResult("weak_prng_generator", 0, False, "no pubkeys", {})

    # Only high-N tiers where accidental hit probability is negligible.
    high = [(n, k, pub) for n, k, pub in puzzles if n >= 40]
    if not high:
        high = puzzles[-5:]

    multi_hit_seeds = 0
    verified_hits = 0
    rng_outer = pyrandom.Random(SEED)
    for _ in range(sample):
        seed = rng_outer.randrange(0, 2**32)
        tier_hits = 0
        for n, k_exp, pub in high:
            r = pyrandom.Random(f"{seed}:{n}".encode())
            lo = 1 << (n - 1)
            width = 1 << (n - 1)
            cand = lo + (r.getrandbits(256) % width)
            if cand == k_exp and verify_private_key(cand, pub):
                tier_hits += 1
                verified_hits += 1
        if tier_hits >= 2:
            multi_hit_seeds += 1

    # Expected false positives: sample * len(high) * (1/2^(n-1)) — tiny for n>=40.
    score = min(1.0, multi_hit_seeds / max(1, sample // 10_000))
    significant = multi_hit_seeds > 0
    return RevelationResult(
        "weak_prng_generator",
        score if significant else verified_hits / max(1, sample * len(high)) * 1e6,
        significant,
        f"sample {sample:,} seeds on N≥40 ({len(high)} tiers): "
        f"{verified_hits} verified hits, {multi_hit_seeds} seeds hit ≥2 tiers",
        {"verified_hits": verified_hits, "multi_hit_seeds": multi_hit_seeds, "sample": sample, "tiers": len(high)},
        "GPU exhaustive Profanity/Randstorm sweep if any multi-tier seed hits.",
    )


def probe_unified_trajectory(keys: list[tuple[int, int]]) -> RevelationResult:
    """Compressibility of tier-ordered key hex concatenation vs random permutation."""
    try:
        import numpy as np
        import zlib
    except ImportError:
        return RevelationResult(
            "unified_keyspace_transforms",
            0,
            False,
            "numpy unavailable",
            {},
            "Install numpy for unified framework probe.",
        )
    ordered = sorted(keys, key=lambda x: x[0])
    blob = "".join(f"{k:064x}" for _n, k in ordered).encode()
    real_ratio = len(blob) / max(len(zlib.compress(blob, 9)), 1)
    randoms = _random_corpora(keys)
    rand_ratios = []
    for rc in randoms[:30]:
        b = "".join(f"{k:064x}" for _n, k in sorted(rc, key=lambda x: x[0])).encode()
        rand_ratios.append(len(b) / max(len(zlib.compress(b, 9)), 1))
    significant = real_ratio < min(rand_ratios) - 0.01
    score = max(0.0, (statistics.mean(rand_ratios) - real_ratio) / statistics.mean(rand_ratios))
    return RevelationResult(
        "unified_keyspace_transforms",
        score,
        significant,
        f"zlib ratio real={real_ratio:.4f} random mean={statistics.mean(rand_ratios):.4f}",
        {"real_ratio": real_ratio, "random_mean": statistics.mean(rand_ratios)},
        "Low compressibility → no simple transform chain across tiers.",
    )


def probe_slot_loo(keys: list[tuple[int, int]]) -> RevelationResult:
    """LOO: does true Δ₂/R₂² fall in middle tercile of held-out calibration?"""
    high = [(n, k) for n, k in keys if n >= 105]
    hits = total = 0
    for n, k in high:
        d = decompose_full(k)
        ratios = []
        for n2, k2 in high:
            if n2 == n:
                continue
            d2 = decompose_full(k2)
            if d2.r2:
                ratios.append(d2.delta2 / (d2.r2 * d2.r2))
        if not ratios:
            continue
        total += 1
        ratio = d.delta2 / (d.r2 * d.r2) if d.r2 else 0
        ratios.sort()
        lo_i = len(ratios) // 3
        hi_i = 2 * len(ratios) // 3
        band = ratios[lo_i:hi_i + 1]
        if band and band[0] <= ratio <= band[-1]:
            hits += 1
    rate = hits / total if total else 0
    return RevelationResult(
        "slot_loo_delta2",
        rate,
        rate > 0.7,
        f"Δ₂/R₂² in LOO middle tercile: {hits}/{total}",
        {"hits": hits, "total": total},
        "Honest hunt prior — weak if rate ≈ 0.33.",
    )


PROBE_MAP: dict[str, Callable[[list[tuple[int, int]]], RevelationResult]] = {
    "hash_chain": probe_hash_chain,
    "affine_consecutive": probe_affine_consecutive,
    "tier_position_bias": probe_tier_position,
    "metadata_trailing": probe_metadata_trailing,
    "fused_r2_predictor": probe_fused_r2,
    "glv_anomaly": probe_glv,
    "weak_prng_generator": probe_weak_prng_sample,
    "unified_keyspace_transforms": probe_unified_trajectory,
    "slot_loo_delta2": probe_slot_loo,
}


def run_discovery(keys: list[tuple[int, int]] | None = None) -> dict:
    keys = keys or corpus()
    results: list[RevelationResult] = []
    for method in CATALOG:
        if method.id in PROBE_MAP and method.runnable:
            results.append(PROBE_MAP[method.id](keys))
    ranked = sorted(results, key=lambda r: r.signal_score, reverse=True)
    return {
        "corpus_size": len(keys),
        "catalog_size": len(CATALOG),
        "probes_run": len(results),
        "catalog": [
            {
                "id": m.id,
                "category": m.category,
                "name": m.name,
                "module": m.module,
                "status": m.status,
                "description": m.description,
            }
            for m in CATALOG
        ],
        "results": [r.as_dict() for r in results],
        "ranked": [r.method_id for r in ranked],
        "top_signal": ranked[0].as_dict() if ranked else None,
        "significant": [r.method_id for r in ranked if r.significant],
    }
