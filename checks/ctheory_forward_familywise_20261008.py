"""Family-wise null check for forward-only R2 ordering.

This is an exploratory retrospective test. It compares a fixed grid of FUSED,
gap-five, and interval-midpoint R2 windows, top-K widths, and evaluation
cutoffs to uniform independent scalar corpora. It performs no elliptic-curve or
private-key search.
"""
from __future__ import annotations

import csv
import argparse
import json
import math
import random
from pathlib import Path

from ctheory_forward_null_20260920 import predict, root9

SEED = 20261008
REPLICATES = 5000
TARGETS = tuple(range(95, 140, 5))
CUTOFFS = (95, 105, 115)
PERCENT_WINDOWS = (0.5, 1, 2, 3, 5)
TOP_K_WINDOWS = (24, 48, 96, 192, 384)


def load_keys() -> dict[int, int]:
    rows = csv.DictReader(Path("data/puzzle_targets.csv").open())
    return {int(row["bits"]): int(row["private_key"], 16)
            for row in rows if row["private_key"]}


def configs(keys: dict[int, int], roots: dict[int, int]) -> list[dict]:
    """Return excess-hit scores for a fixed 45-configuration family."""
    predictions = {
        n: {method: predict(n, roots, method)
            for method in ("fused_2pct", "fused_top96", "gap5_2pct")}
        for n in TARGETS
    }
    results = []
    for cutoff in CUTOFFS:
        targets = [n for n in TARGETS if n >= cutoff]
        for pct in PERCENT_WINDOWS:
            for method in ("fused_2pct", "gap5_2pct", "midpoint"):
                hits, mass = 0, 0.0
                for n in targets:
                    center = (
                        root9(((1 << (n - 1)) + (1 << n) - 1) // 2)
                        if method == "midpoint" else predictions[n][method]
                    )
                    half = max(2, int(center * pct / 100))
                    a, b = max(1, int(center) - half), int(center) + half
                    lo = max(1 << (n - 1), a**9)
                    hi = min(1 << n, (b + 1)**9)
                    hits += lo <= keys[n] < hi
                    mass += max(0, hi - lo) / (1 << (n - 1))
                results.append({
                    "name": f"{method} ±{pct}% N≥{cutoff}",
                    "hits": hits,
                    "uniform_expected_hits": mass,
                    "excess_hits": hits - mass,
                })
        for strategy in ("fused", "midpoint"):
            for top_k in TOP_K_WINDOWS:
                hits, mass = 0, 0.0
                for n in targets:
                    center = (
                        predictions[n]["fused_top96"] if strategy == "fused"
                        else root9(((1 << (n - 1)) + (1 << n) - 1) // 2)
                    )
                    first, last = root9(1 << (n - 1)), root9((1 << n) - 1)
                    a = max(first, min(last - top_k + 1,
                                       math.ceil(center - top_k / 2)))
                    b = min(last, a + top_k - 1)
                    lo = max(1 << (n - 1), a**9)
                    hi = min(1 << n, (b + 1)**9)
                    hits += lo <= keys[n] < hi
                    mass += max(0, hi - lo) / (1 << (n - 1))
                results.append({
                    "name": f"top{top_k}_{strategy} N≥{cutoff}",
                    "hits": hits,
                    "uniform_expected_hits": mass,
                    "excess_hits": hits - mass,
                })
    return results


def wilson_interval(successes: int, trials: int, z: float = 1.959963984540054):
    p = successes / trials
    den = 1 + z*z/trials
    center = (p + z*z/(2*trials))/den
    radius = z*math.sqrt(p*(1-p)/trials + z*z/(4*trials*trials))/den
    return [center-radius, center+radius]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    keys = load_keys()
    if not all(n in keys for n in TARGETS):
        raise ValueError("the target corpus is missing a solved key")
    roots = {n: root9(k) for n, k in keys.items()}
    observed = configs(keys, roots)
    best_observed = max(observed, key=lambda row: row["excess_hits"])

    rng = random.Random(SEED)
    null_maxima = []
    for _ in range(REPLICATES):
        synthetic = {n: (1 << (n - 1)) + rng.getrandbits(n - 1) for n in keys}
        synthetic_roots = {n: root9(k) for n, k in synthetic.items()}
        null_maxima.append(max(row["excess_hits"]
                               for row in configs(synthetic, synthetic_roots)))

    tail = sum(score >= best_observed["excess_hits"] for score in null_maxima)
    null_maxima.sort()
    quantiles = {str(q): null_maxima[round(q * (REPLICATES - 1))]
                 for q in (0.5, 0.9, 0.95, 0.99)}
    output = {
        "claim_id": "CTHEORY_FORWARD_FAMILYWISE_20261008",
        "seed": SEED,
        "replicates": REPLICATES,
        "target_indices": TARGETS,
        "family": {
            "cutoffs": CUTOFFS,
            "percentage_windows": PERCENT_WINDOWS,
            "top_k_windows": TOP_K_WINDOWS,
            "configuration_count": len(observed),
        },
        "observed_configs": observed,
        "best_observed": best_observed,
        "uniform_null_max_score_quantiles": quantiles,
        "familywise_tail_count": tail,
        "familywise_tail_fraction_plus_one": (tail + 1) / (REPLICATES + 1),
        "familywise_tail_wilson_95": wilson_interval(tail, REPLICATES),
        "interpretation": (
            "This retrospective Monte Carlo check asks whether the strongest "
            "score in this fixed 75-rule family is unusual under independent "
            "uniform scalar corpora. It does not model historical research "
            "selection outside this family or establish how puzzle keys were generated."
        ),
        "non_claims": [
            "No prospective validation or guarantee for puzzle #140",
            "No proof the puzzle creator sampled uniformly or independently",
            "No private-key enumeration, elliptic-curve search, or recovery",
            "The fixed family does not account for every model tried in the repository",
        ],
    }
    rendered = json.dumps(output, indent=2)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(rendered + "\n")
    print(rendered)


if __name__ == "__main__":
    main()
