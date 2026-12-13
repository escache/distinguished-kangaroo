"""Backtest half-generator coordinate signatures on every solved puzzle key.

Run: python3 -m research.analysis.half_generator_known_keys_backtest_20261020
"""

import hashlib
import json
import math
import random
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec

from kangaroo_solver.ctheory import cubic_split
from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles
from research.analysis.half_generator_cross_curve_20261020 import add, parameters


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "half_generator_known_keys_backtest_20261020.json"
SEED = 20261020
REPS = 1000


def public_point(k):
    nums = ec.derive_private_key(k, ec.SECP256K1()).public_key().public_numbers()
    return nums.x, nums.y


def matching_digits(a, b, suffix=False):
    if suffix:
        a, b = a[::-1], b[::-1]
    count = 0
    for x, y in zip(a, b):
        if x != y:
            break
        count += 1
    return count


def features(k, n, p, a, H):
    Q = public_point(k)
    half_q = public_point(k * ((n + 1) // 2) % n)
    ref = f"{H[0]:064x}"
    qx = f"{Q[0]:064x}"
    hx = f"{half_q[0]:064x}"
    return {
        "q_prefix": matching_digits(qx, ref),
        "q_suffix": matching_digits(qx, ref, True),
        "half_q_prefix": matching_digits(hx, ref),
        "half_q_suffix": matching_digits(hx, ref, True),
        "q_c1_zero": int(cubic_split(Q[0])[1] == 0),
        "half_q_c1_zero": int(cubic_split(half_q[0])[1] == 0),
    }, Q, half_q


def main():
    p, a, _b, G, n = parameters("secp256k1")
    H = public_point((n + 1) // 2)
    assert add(H, H, p, a) == G
    solved = sorted((item for item in load_puzzles() if item.private_key), key=lambda item: item.number)
    assert len(solved) == 83
    observed_rows = []
    for item in solved:
        k = int(item.private_key, 16)
        assert item.range_min <= k <= item.range_max
        f, Q, half_q = features(k, n, p, a, H)
        assert add(half_q, half_q, p, a) == Q
        prefix = "02" if Q[1] % 2 == 0 else "03"
        assert prefix + f"{Q[0]:064x}" == item.public_key.lower()
        observed_rows.append(f)
    names = sorted(observed_rows[0])
    observed = {name: sum(row[name] for row in observed_rows) / len(observed_rows) for name in names}
    rng = random.Random(SEED)
    controls = {name: [] for name in names}
    for _ in range(REPS):
        sums = dict.fromkeys(names, 0)
        for item in solved:
            k = rng.randrange(item.range_min, item.range_max + 1)
            f, _, _ = features(k, n, p, a, H)
            for name in names:
                sums[name] += f[name]
        for name in names:
            controls[name].append(sums[name] / len(solved))
    results = {}
    for name in names:
        vals = controls[name]
        mean = sum(vals) / REPS
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / REPS)
        results[name] = {"observed": observed[name], "control_mean": mean,
                         "control_sd": sd, "z": (observed[name] - mean) / sd,
                         "raw_p": (1 + sum(abs(v - mean) >= abs(observed[name] - mean)
                                           for v in vals)) / (REPS + 1)}
    max_observed = max(abs(v["z"]) for v in results.values())
    max_controls = [max(abs((controls[name][i] - results[name]["control_mean"]) /
                            results[name]["control_sd"]) for name in names)
                    for i in range(REPS)]
    payload = {
        "assertion_tested": "All 83 solved Bitcoin puzzle keys: Q=kG=2kH and 2(Q/2)=Q; six prespecified coordinate metrics against interval-matched controls",
        "nonclaim": "The finite test cannot exclude an untested creator-specific generator relation",
        "seed": SEED, "control_repetitions": REPS, "solved_tiers": [x.number for x in solved],
        "public_keys_verified": len(solved), "generator_basis_verified": len(solved),
        "metrics": results, "observed_max_abs_z": max_observed,
        "familywise_p": (1 + sum(v >= max_observed for v in max_controls)) / (REPS + 1),
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("verified", len(solved), "max |z|", round(max_observed, 3),
          "familywise p", round(payload["familywise_p"], 4))
    for name, row in results.items():
        print(name, "observed", round(row["observed"], 4), "control", round(row["control_mean"], 4),
              "z", round(row["z"], 3))
    print(OUT)


if __name__ == "__main__":
    main()
