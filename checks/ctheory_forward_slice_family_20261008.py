"""Selection-adjusted forward R2 test across contiguous tier slices."""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from pathlib import Path

from ctheory_forward_null_20260920 import predict, root9

SEED = 20261009
REPLICATES = 2000
TARGETS = tuple(range(70, 140, 5))
MIN_SLICE = 5
PERCENT_WINDOWS = (1, 2)
RULES = (
    "fused_2pct", "gap5_2pct", "midpoint", "top96_fused", "top96_midpoint"
)
def load_keys() -> dict[int, int]:
    rows = csv.DictReader(Path("data/puzzle_targets.csv").open())
    return {int(row["bits"]): int(row["private_key"], 16)
            for row in rows if row["private_key"]}


def interval(n: int, center: float, *, pct: float | None = None,
             top_k: int | None = None) -> tuple[int, int, float]:
    """Return root endpoints and exact scalar interval mass (as a float)."""
    first, last = root9(1 << (n - 1)), root9((1 << n) - 1)
    if top_k is not None:
        a = max(first, min(last - top_k + 1, math.ceil(center - top_k / 2)))
        b = min(last, a + top_k - 1)
    else:
        assert pct is not None
        half = max(2, int(center * pct / 100))
        a, b = max(1, int(center) - half), int(center) + half
    lo, hi = max(1 << (n - 1), a**9), min(1 << n, (b + 1)**9)
    mass = max(0, hi - lo) / (1 << (n - 1))
    return a, b, mass


def target_rules(keys: dict[int, int], roots: dict[int, int]):
    """Compute per-target hit/mass values for each fixed predictor rule."""
    by_rule: dict[str, list[tuple[int, float]]] = {}
    for n in TARGETS:
        fused = predict(n, roots, "fused_2pct")
        gap5 = predict(n, roots, "gap5_2pct")
        mid = root9(((1 << (n - 1)) + (1 << n) - 1) // 2)
        centers = {
            "fused_2pct": fused,
            "gap5_2pct": gap5,
            "midpoint": mid,
            "top96_fused": fused,
            "top96_midpoint": mid,
        }
        for rule, center in centers.items():
            for pct in PERCENT_WINDOWS if rule in ("fused_2pct", "gap5_2pct", "midpoint") else (None,):
                if pct is None:
                    a, b, mass = interval(n, center, top_k=96)
                    name = rule
                else:
                    a, b, mass = interval(n, center, pct=pct)
                    name = f"{rule}_pm{pct}"
                hit = a <= roots[n] <= b
                by_rule.setdefault(name, []).append((int(hit), mass))
    return by_rule


def score_family(keys: dict[int, int], roots: dict[int, int]):
    per_rule = target_rules(keys, roots)
    scored = []
    count = len(TARGETS)
    for name, rows in per_rule.items():
        if len(rows) != count:
            raise AssertionError(f"incomplete target rows for {name}: {len(rows)}")
        for start in range(count):
            for end in range(start + MIN_SLICE, count + 1):
                hits = sum(row[0] for row in rows[start:end])
                mass = sum(row[1] for row in rows[start:end])
                scored.append({
                    "rule": name,
                    "first_n": TARGETS[start],
                    "last_n": TARGETS[end - 1],
                    "count": end - start,
                    "hits": hits,
                    "uniform_expected_hits": mass,
                    "excess_hits": hits - mass,
                })
    return scored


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
        raise ValueError("missing a solved puzzle key in tested tier range")
    roots = {n: root9(k) for n, k in keys.items()}
    observed = score_family(keys, roots)
    best = max(observed, key=lambda row: row["excess_hits"])

    rng = random.Random(SEED)
    null_maxima = []
    for _ in range(REPLICATES):
        synthetic = {n: (1 << (n - 1)) + rng.getrandbits(n - 1) for n in keys}
        synthetic_roots = {n: root9(k) for n, k in synthetic.items()}
        null_maxima.append(max(row["excess_hits"]
                               for row in score_family(synthetic, synthetic_roots)))
    tail = sum(value >= best["excess_hits"] for value in null_maxima)
    null_maxima.sort()
    output = {
        "claim_id": "CTHEORY_FORWARD_SLICE_FAMILY_20261008",
        "seed": SEED,
        "replicates": REPLICATES,
        "target_indices": TARGETS,
        "minimum_contiguous_slice_length": MIN_SLICE,
        "predictor_rules": [
            "forward-refitted FUSED ±1% and ±2%",
            "gap-five ±1% and ±2%",
            "interval-midpoint ±1% and ±2%",
            "forward FUSED top-96 roots",
            "interval-midpoint top-96 roots",
        ],
        "configurations": len(observed),
        "best_observed": best,
        "top_observed": sorted(observed, key=lambda row: row["excess_hits"], reverse=True)[:20],
        "uniform_null_max_score_quantiles": {
            str(q): null_maxima[round(q * (REPLICATES - 1))]
            for q in (0.5, 0.9, 0.95, 0.99)
        },
        "familywise_tail_count": tail,
        "familywise_tail_fraction_plus_one": (tail + 1) / (REPLICATES + 1),
        "familywise_tail_wilson_95": wilson_interval(tail, REPLICATES),
        "interpretation": (
            "Retrospective comparison against independent uniform scalar corpora, "
            "maximized over all contiguous slices of at least five 5-tier targets "
            "from #70 through #135 and a fixed family of predictor/window rules. "
            "It does not adjust for all analyses or hypotheses explored elsewhere "
            "in the repository."
        ),
        "non_claims": [
            "No prospective validation or guarantee for puzzle #140",
            "No proof of uniform or independent puzzle-key generation",
            "No exhaustive correction for every repository analysis",
            "No private-key enumeration or recovery",
        ],
    }
    rendered = json.dumps(output, indent=2)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(rendered + "\n")
    print(rendered)


if __name__ == "__main__":
    main()
