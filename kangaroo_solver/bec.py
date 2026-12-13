"""
Bounded ECDLP Certificate (BEC) — audit envelope for GPU hunt manifests.

Tier I: interval math on declared ``d1_lo``/``d1_hi`` bounds.
Tier II: CLI partial fingerprints, TRAILING Hamming baseline, sigma calibration refs.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .ctheory import TRAILING_138, decompose_level3
from .d1_narrowing import (
    HIGH_N_CALIBRATION,
    HIGH_N_D1_RATIO_MAX,
    HIGH_N_D1_RATIO_MIN,
    interval_reduction_pct,
)
from .puzzle_db import load_puzzles
from .set_bits import (
    cli_fingerprint,
    d1_ratio_quantile,
    trailing_hamming_stats,
)

BEC_SCHEMA_VERSION = "1.0.0"
CORPUS_SOLVED_KEYS = 83

TIER_NOTES = {
    "I": "cubic identity, anchors, sqrt-law costing",
    "II": "Σ(N), CLI_fp, TRAILING Hamming baseline, FUSED-first ordering",
    "III": "popcount narrowing, TRAILING-as-key, wrapped CT at #135",
}


def corpus_version() -> str:
    solved = sum(1 for p in load_puzzles() if p.solved and p.private_key)
    return f"solved_{solved}"


def sigma_calibration() -> dict[str, Any]:
    """Versioned calibration refs for Σ(N) planners (reproduce via analyze_* scripts)."""
    return {
        "d1_high_n_minmax": {
            "version": "1",
            "calibration_ns": list(HIGH_N_CALIBRATION),
            "d1_ratio_lo": HIGH_N_D1_RATIO_MIN,
            "d1_ratio_hi": HIGH_N_D1_RATIO_MAX,
            "tier": "II",
            "loo_phase1": "4/6",
            "reproduce": "python3 analyze_d1_narrowing.py",
        },
        "r2_two_phase": {
            "tier": "II",
            "loo": "6/12",
            "width_cut_pct": 51.0,
            "reproduce": "python3 analyze_search_narrowing.py",
        },
        "cli_fingerprint": {
            "tier": "II",
            "formula": "(g3, c1, c2, quantile(D1/R1²), pop(D1), D1 & 0xFFFF)",
            "unique_solved": "83/83",
            "loo_collisions_min_n67": "0/16",
            "reproduce": "python3 analyze_set_bits.py",
        },
        "cli_clustering_osint": {
            "tier": "II",
            "reproduce": "python3 analyze_cli_clustering.py",
            "note": "coinbase consolidation links; CLI_fp unavailable without k",
        },
        "popcount_narrowing": {
            "tier": "III",
            "status": "falsified",
            "loo_pop_d1_15pct": "5/16",
        },
        "trailing_as_key": {
            "tier": "III",
            "status": "falsified",
            "trailing_is_k135": False,
        },
    }


def cli_partial_from_slot(
    slot: dict[str, Any],
    n: int,
    *,
    d1_lo: int | None = None,
    d1_hi: int | None = None,
) -> dict[str, Any]:
    """
    Hypothesis CLI fingerprint from hunt slot parameters (no private key).

    ``pop_d1`` and ``mask_lo16`` are unknown until a hit; ``d1_ratio_q`` uses the
  declared D1 band midpoint when bounds are present.
    """
    r2 = int(slot["r2"])
    _, g3, _ = decompose_level3(r2)
    partial: dict[str, Any] = {
        "n": n,
        "g3": g3,
        "c1": int(slot["c1"]),
        "c2": int(slot["c2"]),
        "r2": r2,
        "delta2": int(slot["delta2"]),
        "r1": int(slot["r1"]),
        "pop_d1": None,
        "mask_lo16": None,
        "source": "slot",
    }
    if d1_lo is not None and d1_hi is not None:
        r1 = int(slot["r1"])
        mid = (d1_lo + d1_hi) // 2
        partial["d1_lo"] = d1_lo
        partial["d1_hi"] = d1_hi
        partial["d1_ratio_q"] = d1_ratio_quantile(mid, r1)
        partial["d1_ratio_q_lo"] = d1_ratio_quantile(d1_lo, r1)
        partial["d1_ratio_q_hi"] = d1_ratio_quantile(d1_hi, r1)
        partial["d1_band_narrow_pct"] = interval_reduction_pct(r1, d1_lo, d1_hi)
    else:
        partial["d1_ratio_q"] = None
    return partial


def hypothesis_fp_tuple(cli_partial: dict[str, Any]) -> tuple[int | None, ...]:
    """Canonical CLI_fp tuple (unknown D1 fields encoded as None)."""
    return (
        cli_partial.get("g3"),
        cli_partial.get("c1"),
        cli_partial.get("c2"),
        cli_partial.get("d1_ratio_q"),
        cli_partial.get("pop_d1"),
        cli_partial.get("mask_lo16"),
    )


def trailing_hypothesis(n: int) -> dict[str, Any]:
    """TRAILING_138 decomposition as Tier-II metadata hypothesis (not k135)."""
    fp = cli_fingerprint(TRAILING_138, n)
    ham = trailing_hamming_stats(min_n=67)
    return {
        "trailing_hex": hex(TRAILING_138),
        "cli_partial": {
            "g3": fp.g3,
            "c1": fp.c1,
            "c2": fp.c2,
            "d1_ratio_q": fp.d1_ratio_q,
            "pop_d1": fp.pop_d1,
            "mask_lo16": fp.mask_lo16,
            "pop_k": fp.pop_k,
            "source": "trailing_138",
        },
        "hypothesis_fp": list(fp.as_tuple()),
        "hamming_baseline": ham,
        "tier": "II",
        "note": "TRAILING ≠ k135; expect Hamming ≈ 66 vs solved keys",
    }


def build_bec_envelope(
    *,
    n: int,
    tier: str,
    d1_preset: str,
    d1_phase: int | None,
    pubkey: str,
    address: str,
    k_lo: int,
    k_hi: int,
) -> dict[str, Any]:
    """Manifest-level BEC block (pre-hunt; ``result`` filled by ``attest_result``)."""
    return {
        "schema_version": BEC_SCHEMA_VERSION,
        "layer": "L4",
        "puzzle": n,
        "pubkey": pubkey,
        "address": address,
        "puzzle_range": {"lo_hex": hex(k_lo), "hi_hex": hex(k_hi)},
        "corpus": {
            "version": corpus_version(),
            "solved_keys": CORPUS_SOLVED_KEYS,
            "tier_notes": TIER_NOTES,
        },
        "sigma": sigma_calibration(),
        "hunt": {
            "tier": tier,
            "d1_preset": d1_preset,
            "d1_phase": d1_phase,
        },
        "trailing_hypothesis": trailing_hypothesis(n),
        "set_bits": {
            "cli_fp_role": "audit_clustering",
            "popcount_narrowing": "falsified",
            "trailing_hamming_baseline": trailing_hamming_stats(min_n=67),
        },
        "result": None,
        "manifest_sha256": None,
    }


def enrich_config(
    config: dict[str, Any],
    slot: dict[str, Any],
    n: int,
) -> dict[str, Any]:
    """Attach per-config ``cli_partial`` and ``hypothesis_fp`` for audit clustering."""
    partial = cli_partial_from_slot(
        slot,
        n,
        d1_lo=config.get("d1_lo"),
        d1_hi=config.get("d1_hi"),
    )
    return {
        **config,
        "cli_partial": partial,
        "hypothesis_fp": list(hypothesis_fp_tuple(partial)),
    }


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def manifest_digest(manifest: dict[str, Any]) -> str:
    """SHA-256 of manifest with ``bec.manifest_sha256`` cleared."""
    copy = json.loads(json.dumps(manifest))
    bec = copy.get("bec")
    if isinstance(bec, dict):
        bec["manifest_sha256"] = None
    return hashlib.sha256(_canonical_json(copy).encode()).hexdigest()


def finalize_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Compute and attach ``bec.manifest_sha256``."""
    if "bec" not in manifest:
        return manifest
    digest = manifest_digest(manifest)
    manifest["bec"]["manifest_sha256"] = digest
    return manifest


def attest_result(
    manifest: dict[str, Any],
    *,
    result: str,
    ops_attested: float | None = None,
    wall_seconds: float | None = None,
    k_hex: str | None = None,
) -> dict[str, Any]:
    """Post-hunt BEC update (HIT or MISS). Recomputes manifest digest."""
    if "bec" not in manifest:
        raise ValueError("manifest missing bec envelope")
    manifest["bec"]["result"] = {
        "status": result,
        "ops_attested": ops_attested,
        "wall_seconds": wall_seconds,
        "k_hex": k_hex,
    }
    return finalize_manifest(manifest)


def slots_searched_from_configs(configs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """BEC slot list derived from exported configs."""
    out: list[dict[str, Any]] = []
    for c in configs:
        out.append({
            "id": c.get("id"),
            "r2": c.get("r2"),
            "c2": c.get("c2"),
            "delta2": c.get("delta2"),
            "r1": c.get("r1"),
            "c1": c.get("c1"),
            "d1_lo": c.get("d1_lo"),
            "d1_hi": c.get("d1_hi"),
            "d1_preset": c.get("d1_preset"),
            "d1_phase": c.get("d1_phase"),
            "hypothesis_fp": c.get("hypothesis_fp"),
        })
    return out
