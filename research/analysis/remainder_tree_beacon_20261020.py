"""Familywise test of deeper cubic remainder and permutation-tree features.

Run: python3 -m research.analysis.remainder_tree_beacon_20261020
"""

import hashlib
import itertools
import json
import math
import random
from pathlib import Path

from kangaroo_solver.ctheory import cubic_split, decompose_full
from kangaroo_solver.puzzle_db import load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "remainder_tree_beacon_20261020.json"
SEED = 20261020
REPS = 3000
NAMES = ("d1", "delta2", "delta3", "delta4")
PARENTS = ("r1", "r2", "s3", "s4")
PERMS = tuple(itertools.permutations(range(4)))


def child_features(value):
    r, c, rem = cubic_split(value)
    assert r**3 + c * r * r + rem == value
    u = rem / (r * r) if r else 0.0
    r2, c2, rem2 = cubic_split(rem)
    assert r2**3 + c2 * r2 * r2 + rem2 == rem
    u2 = rem2 / (r2 * r2) if r2 else 0.0
    return c, u, c2, u2


def vector(key):
    d = decompose_full(key)
    features = {}
    roots = []
    for name, parent in zip(NAMES, PARENTS):
        value = getattr(d, name)
        anchor = getattr(d, parent)
        normalized = value / (anchor * anchor) if anchor else 0.0
        roots.append(normalized)
        features[f"{name}.normalized"] = normalized
        c, u, c2, u2 = child_features(value)
        features[f"{name}.child_coefficient"] = c
        features[f"{name}.child_remainder"] = u
        features[f"{name}.grandchild_coefficient"] = c2
        features[f"{name}.grandchild_remainder"] = u2
    for i, j in itertools.combinations(range(4), 2):
        features[f"order.{NAMES[i]}>{NAMES[j]}"] = float(roots[i] > roots[j])
    ordering = tuple(sorted(range(4), key=lambda i: (roots[i], i)))
    for perm in PERMS:
        features["permutation." + "".join(map(str, perm))] = float(ordering == perm)
    return features


def summarize(rows):
    ns = [n for n, _ in rows]
    keys = sorted(rows[0][1])
    mean_n = sum(ns) / len(ns)
    out = {}
    for name in keys:
        values = [f[name] for _, f in rows]
        out["mean." + name] = sum(values) / len(values)
        if name.startswith("permutation.") or name.startswith("order."):
            continue
        out["trend." + name] = sum((n - mean_n) * v for n, v in zip(ns, values)) / len(values)
    return out


def main():
    puzzles = sorted((p for p in load_puzzles() if p.private_key and 67 <= p.number <= 135),
                     key=lambda p: p.number)
    assert len(puzzles) == 17
    observed = summarize([(p.number, vector(int(p.private_key, 16))) for p in puzzles])
    names = sorted(observed)
    rng = random.Random(SEED)
    controls = {name: [] for name in names}
    for _ in range(REPS):
        trial = summarize([(p.number, vector(rng.randrange(p.range_min, p.range_max + 1)))
                           for p in puzzles])
        for name in names:
            controls[name].append(trial[name])
    standardized = {}
    for name in names:
        vals = controls[name]
        mean = sum(vals) / REPS
        variance = sum((v - mean) ** 2 for v in vals) / REPS
        sd = math.sqrt(variance)
        if sd:
            standardized[name] = {
                "observed": observed[name], "control_mean": mean, "control_sd": sd,
                "z": (observed[name] - mean) / sd,
                "unadjusted_two_sided_p": (1 + sum(abs(v - mean) >= abs(observed[name] - mean) for v in vals)) / (REPS + 1),
            }
    max_observed = max(abs(item["z"]) for item in standardized.values())
    max_controls = []
    for i in range(REPS):
        max_controls.append(max(abs((controls[name][i] - item["control_mean"]) / item["control_sd"])
                                for name, item in standardized.items()))
    familywise_p = (1 + sum(v >= max_observed for v in max_controls)) / (REPS + 1)
    ranked = sorted(standardized.items(), key=lambda pair: -abs(pair[1]["z"]))
    payload = {
        "contract": "17 solved high-tier keys; 4 top-level remainder roots, 2 extra cubic depths, all 6 root order comparisons and 24 root-order permutations; mean and index trend where applicable",
        "null": "uniform keys in each matching puzzle interval; entire feature family replayed",
        "seed": SEED, "control_repetitions": REPS,
        "solved_tiers": [p.number for p in puzzles],
        "tested_feature_statistics": len(standardized),
        "constant_statistics_excluded": len(names) - len(standardized),
        "observed_max_abs_z": max_observed,
        "familywise_p": familywise_p,
        "top_statistics": [{"name": name, **item} for name, item in ranked[:15]],
        "all_statistics": standardized,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("statistics", len(standardized), "max |z|", round(max_observed, 3),
          "familywise p", round(familywise_p, 4))
    for name, item in ranked[:5]:
        print(name, "z", round(item["z"], 3), "raw p", round(item["unadjusted_two_sided_p"], 4))
    print(OUT)


if __name__ == "__main__":
    main()
