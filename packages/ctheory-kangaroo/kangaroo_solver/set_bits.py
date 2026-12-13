"""
Set-bit / Hamming analysis for C-Theory keys and TRAILING metadata.

Tier I: exact popcount and Hamming on known integers.
Tier II: CLI fingerprint + LOO bands (heuristic, not narrowing).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Iterator

from .ctheory import TRAILING_138, decompose_full, decompose_level1
from .puzzle_db import PuzzleTarget, load_puzzles


@dataclass(frozen=True)
class CliFingerprint:
    n: int
    g3: int
    c1: int
    c2: int
    d1_ratio_q: int  # quantile bucket 0..4 of D1/R1²
    pop_d1: int
    mask_lo16: int  # D1 & 0xFFFF
    pop_k: int
    pop_delta2: int

    def as_tuple(self) -> tuple[int, ...]:
        return (self.g3, self.c1, self.c2, self.d1_ratio_q, self.pop_d1, self.mask_lo16)


def hamming_int(a: int, b: int) -> int:
    """Bitwise Hamming distance on minimal bit-width covering both values."""
    width = max(a.bit_length(), b.bit_length(), 1)
    mask = (1 << width) - 1
    return (a ^ b).bit_count()


def d1_ratio_quantile(d1: int, r1: int, *, buckets: int = 5) -> int:
    r1_sq = r1 * r1
    if r1_sq <= 0:
        return 0
    ratio = d1 / r1_sq
    return min(buckets - 1, int(ratio * buckets))


def cli_fingerprint(k: int, n: int) -> CliFingerprint:
    d = decompose_full(k)
    return CliFingerprint(
        n=n,
        g3=d.g3,
        c1=d.c1,
        c2=d.c2,
        d1_ratio_q=d1_ratio_quantile(d.d1, d.r1),
        pop_d1=d.d1.bit_count(),
        mask_lo16=d.d1 & 0xFFFF,
        pop_k=k.bit_count(),
        pop_delta2=d.delta2.bit_count(),
    )


def popcount_zscore(pop: int, n: int) -> float:
    """Z-score vs N/2 with sd ≈ sqrt(N)/2 (uniform in full n-bit interval)."""
    if n <= 0:
        return 0.0
    sd = (n ** 0.5) / 2
    return (pop - n / 2) / sd if sd else 0.0


def iter_solved_rows(*, min_n: int = 1) -> Iterator[dict]:
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        r1_sq = d.r1 * d.r1
        trail_ham = hamming_int(k, TRAILING_138)
        trail_and = k & TRAILING_138
        fp = cli_fingerprint(k, p.number)
        yield {
            "n": p.number,
            "k": k,
            "r1": d.r1,
            "d1": d.d1,
            "delta2": d.delta2,
            "pop_k": k.bit_count(),
            "pop_d1": d.d1.bit_count(),
            "pop_delta2": d.delta2.bit_count(),
            "pop_k_density": k.bit_count() / max(1, k.bit_length()),
            "pop_d1_density": d.d1.bit_count() / max(1, d.d1.bit_length()),
            "d1_ratio": d.d1 / r1_sq if r1_sq else 0.0,
            "pop_z": popcount_zscore(k.bit_count(), p.number),
            "trail_hamming": trail_ham,
            "trail_and_pop": trail_and.bit_count(),
            "trail_and_bits": trail_and.bit_length(),
            "fingerprint": fp,
        }


def summarize_popcount(*, min_n: int = 1) -> dict:
    rows = list(iter_solved_rows(min_n=min_n))
    if not rows:
        return {"count": 0}
    pops = [r["pop_k"] for r in rows]
    zs = [r["pop_z"] for r in rows]
    outliers = [r for r in rows if abs(r["pop_z"]) > 2]
    return {
        "count": len(rows),
        "pop_k_mean": round(statistics.mean(pops), 2),
        "pop_k_min": min(pops),
        "pop_k_max": max(pops),
        "mean_abs_pop_minus_n_half": round(
            statistics.mean(abs(r["pop_k"] - r["n"] / 2) for r in rows), 2,
        ),
        "outliers_z_gt_2": len(outliers),
        "outlier_ns": [r["n"] for r in outliers],
        "trailing_popcount": TRAILING_138.bit_count(),
        "trailing_bits": TRAILING_138.bit_length(),
    }


def loo_popcount_band(*, min_n: int = 67, width: float = 0.15) -> tuple[int, int]:
    """
    LOO: predict pop(D1) in train_mean ± width * train_mean.
    width=0.15 → ±15% relative band on popcount(D1).
    """
    rows = list(iter_solved_rows(min_n=min_n))
    hits = total = 0
    for i, row in enumerate(rows):
        train = [r["pop_d1"] for j, r in enumerate(rows) if j != i]
        if len(train) < 3:
            continue
        center = statistics.mean(train)
        lo = int(center * (1 - width))
        hi = int(center * (1 + width))
        total += 1
        if lo <= row["pop_d1"] <= hi:
            hits += 1
    return hits, total


def loo_mask_lo16_exact(*, min_n: int = 67) -> tuple[int, int]:
    """LOO: D1 & 0xFFFF equals held-out value — always misses unless duplicate."""
    rows = list(iter_solved_rows(min_n=min_n))
    hits = total = 0
    for i, row in enumerate(rows):
        mask = row["d1"] & 0xFFFF
        train_masks = {(r["d1"] & 0xFFFF) for j, r in enumerate(rows) if j != i}
        total += 1
        if mask in train_masks:
            hits += 1
    return hits, total


def loo_cli_fingerprint(*, min_n: int = 67) -> tuple[int, int]:
    """LOO: full CLI tuple match on train set."""
    rows = list(iter_solved_rows(min_n=min_n))
    hits = total = 0
    for i, row in enumerate(rows):
        fp = row["fingerprint"].as_tuple()
        train = {r["fingerprint"].as_tuple() for j, r in enumerate(rows) if j != i}
        total += 1
        if fp in train:
            hits += 1
    return hits, total


def fingerprint_clusters(*, min_n: int = 67) -> dict:
    """Cluster solved keys by CLI fingerprint tuple."""
    rows = list(iter_solved_rows(min_n=min_n))
    by_fp: dict[tuple[int, ...], list[int]] = {}
    for r in rows:
        key = r["fingerprint"].as_tuple()
        by_fp.setdefault(key, []).append(r["n"])
    multi = {str(k): v for k, v in by_fp.items() if len(v) > 1}
    return {
        "keys": len(rows),
        "unique_fingerprints": len(by_fp),
        "collision_groups": multi,
        "mean_keys_per_fp": round(len(rows) / max(1, len(by_fp)), 3),
    }


def trailing_hamming_stats(*, min_n: int = 67) -> dict:
    rows = [r for r in iter_solved_rows(min_n=min_n) if r["n"] != 135]
    if not rows:
        return {}
    hams = [r["trail_hamming"] for r in rows]
    # #135 hypothetical: TRAILING in range but not k135
    p135 = next((p for p in load_puzzles() if p.number == 135), None)
    in_range = (
        p135 is not None
        and p135.range_min <= TRAILING_138 <= p135.range_max
    )
    return {
        "count": len(hams),
        "hamming_min": min(hams),
        "hamming_max": max(hams),
        "hamming_mean": round(statistics.mean(hams), 1),
        "trailing_in_p135_range": in_range,
        "trailing_is_k135": False,
    }


def spent_puzzle_fingerprints() -> list[dict]:
    """All solved puzzle keys from DB (spent when claimed)."""
    out: list[dict] = []
    for r in iter_solved_rows(min_n=1):
        fp = r["fingerprint"]
        out.append({
            "n": r["n"],
            "fingerprint": fp.as_tuple(),
            "pop_k": r["pop_k"],
            "pop_d1": r["pop_d1"],
            "trail_hamming": r["trail_hamming"],
        })
    return out


def run_audit(*, min_n: int = 67) -> dict:
    pop = summarize_popcount(min_n=1)
    pop_hn = summarize_popcount(min_n=105)
    loo_pop, loo_pop_t = loo_popcount_band(min_n=min_n)
    loo_mask, loo_mask_t = loo_mask_lo16_exact(min_n=min_n)
    loo_cli, loo_cli_t = loo_cli_fingerprint(min_n=min_n)
    clusters = fingerprint_clusters(min_n=1)
    clusters_loo = fingerprint_clusters(min_n=min_n)
    trail = trailing_hamming_stats(min_n=min_n)
    rows = list(iter_solved_rows(min_n=min_n))
    corr_num = 0.0
    if len(rows) >= 4:
        ratios = [r["d1_ratio"] for r in rows]
        pd1 = [r["pop_d1"] for r in rows]
        mx = sum((a - statistics.mean(ratios)) * (b - statistics.mean(pd1))
                 for a, b in zip(ratios, pd1))
        den = (
            sum((a - statistics.mean(ratios)) ** 2 for a in ratios)
            * sum((b - statistics.mean(pd1)) ** 2 for b in pd1)
        ) ** 0.5
        corr_num = round(mx / den, 3) if den else 0.0

    return {
        "min_n": min_n,
        "popcount_all": pop,
        "popcount_n_ge_105": pop_hn,
        "corr_d1_ratio_pop_d1": corr_num,
        "loo_pop_d1_band_15pct": {"hits": loo_pop, "total": loo_pop_t},
        "loo_mask_lo16_in_train": {"hits": loo_mask, "total": loo_mask_t},
        "loo_cli_fingerprint": {"hits": loo_cli, "total": loo_cli_t},
        "cli_clusters_all": clusters,
        "cli_clusters_loo_tier": clusters_loo,
        "trailing_hamming": trail,
        "spent_puzzle_count": len(spent_puzzle_fingerprints()),
        "verdicts": {
            "popcount_bias": "falsified" if pop.get("outliers_z_gt_2", 0) <= 2 else "weak_signal",
            "pop_d1_narrowing": "falsified" if loo_pop_t and loo_pop / loo_pop_t < 0.5 else "weak",
            "cli_fingerprint_unique": clusters["unique_fingerprints"] == clusters["keys"],
            "trailing_hamming_predicts_k": "not_tested_blind",
        },
    }
