"""Predeclared high-tier cubic-remainder holdout against range-matched controls.

Run from repository root: python3 -m research.analysis.remainder_holdout_20261019
Training tiers: solved N=67..100. Held-out tiers: solved N=105..135.
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

from kangaroo_solver.ctheory import decompose_full, reconstruct_full
from kangaroo_solver.puzzle_db import load_puzzles


SEED = 20261019
REPS = 2000
FIELDS = (("d1", "r1"), ("delta2", "r2"), ("delta3", "s3"), ("delta4", "s4"))
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "remainder_holdout_20261019.json"


def features(key: int) -> dict[str, float]:
    d = decompose_full(key)
    assert reconstruct_full(d) == key
    return {name: getattr(d, name) / getattr(d, base) ** 2 for name, base in FIELDS}


def fit(xs: list[int], ys: list[float], model: str):
    if model == "mean":
        return (sum(ys) / len(ys), 0.0)
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0
    return (my - slope * mx, slope)


def predict(params, x):
    return min(1.0, max(0.0, params[0] + params[1] * x))


def evaluate(rows):
    train = [(n, f) for n, f in rows if n <= 100]
    test = [(n, f) for n, f in rows if n >= 105]
    out = {}
    for field, _ in FIELDS:
        xs = [n for n, _ in train]
        ys = [f[field] for _, f in train]
        cv = {}
        for model in ("mean", "linear"):
            cv[model] = sum(
                (predict(fit(xs[:i] + xs[i + 1 :], ys[:i] + ys[i + 1 :], model), xs[i]) - ys[i]) ** 2
                for i in range(len(xs))
            )
        model = min(("mean", "linear"), key=lambda m: (cv[m], m))
        params = fit(xs, ys, model)
        actual = [f[field] for _, f in test]
        preds = [predict(params, n) for n, _ in test]
        mse = sum((a - p) ** 2 for a, p in zip(actual, preds)) / len(test)
        midpoint_mse = sum((a - 0.5) ** 2 for a in actual) / len(test)
        out[field] = {
            "selected_model": model,
            "train_cv_sse": cv,
            "holdout_actual": actual,
            "holdout_predictions": preds,
            "holdout_mse": mse,
            "holdout_midpoint_mse": midpoint_mse,
            "gain_over_midpoint": midpoint_mse - mse,
        }
    return out


def main():
    puzzles = sorted(
        (p for p in load_puzzles() if p.private_key and 67 <= p.number <= 135),
        key=lambda p: p.number,
    )
    assert len(puzzles) == 17
    assert len([p for p in puzzles if p.number <= 100]) == 10
    actual_rows = [(p.number, features(int(p.private_key, 16))) for p in puzzles]
    actual = evaluate(actual_rows)
    rng = random.Random(SEED)
    gains = {name: [] for name, _ in FIELDS}
    null_mses = {name: [] for name, _ in FIELDS}
    for _ in range(REPS):
        rows = [(p.number, features(rng.randrange(p.range_min, p.range_max + 1))) for p in puzzles]
        result = evaluate(rows)
        for name, _ in FIELDS:
            gains[name].append(result[name]["gain_over_midpoint"])
            null_mses[name].append(result[name]["holdout_mse"])
    for name, _ in FIELDS:
        item = actual[name]
        item["control_gain_mean"] = sum(gains[name]) / REPS
        item["control_mse_mean"] = sum(null_mses[name]) / REPS
        item["control_p_gain_ge_actual"] = (1 + sum(x >= item["gain_over_midpoint"] for x in gains[name])) / (REPS + 1)
        item["control_p_mse_le_actual"] = (1 + sum(x <= item["holdout_mse"] for x in null_mses[name])) / (REPS + 1)
    payload = {
        "seed": SEED, "control_repetitions": REPS,
        "training_tiers": [p.number for p in puzzles if p.number <= 100],
        "holdout_tiers": [p.number for p in puzzles if p.number >= 105],
        "normalization": "remainder / parent_anchor^2",
        "models": ["mean", "linear"],
        "selection": "training leave-one-out squared error, separately per field",
        "control": "uniform random private key within each original tier; full pipeline replayed",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "results": actual,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    for name, item in actual.items():
        print(name, item["selected_model"], "mse", round(item["holdout_mse"], 5),
              "gain", round(item["gain_over_midpoint"], 5),
              "p_gain", round(item["control_p_gain_ge_actual"], 4))
    print(OUT)


if __name__ == "__main__":
    main()
