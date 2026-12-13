"""Index-only prediction of normalized puzzle-key offset with held-out tiers.

Run: python3 -m research.analysis.index_offset_holdout_20261019
"""

import json
import random
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "index_offset_holdout_20261019.json"
MODELS = ("mean", "linear", "quadratic", "reciprocal")
SEED = 20261019
REPS = 3000


def basis(n, model):
    t = (n - 80) / 50
    if model == "mean":
        return [1.0]
    if model == "linear":
        return [1.0, t]
    if model == "quadratic":
        return [1.0, t, t * t]
    return [1.0, 80 / n]


def solve(matrix, vector):
    size = len(vector)
    aug = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda row: abs(aug[row][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        scale = aug[col][col]
        if abs(scale) < 1e-12:
            raise ArithmeticError("singular design")
        aug[col] = [x / scale for x in aug[col]]
        for row in range(size):
            if row == col:
                continue
            factor = aug[row][col]
            aug[row] = [x - factor * y for x, y in zip(aug[row], aug[col])]
    return [row[-1] for row in aug]


def fit(rows, model):
    vectors = [basis(n, model) for n, _ in rows]
    size = len(vectors[0])
    gram = [[sum(v[i] * v[j] for v in vectors) for j in range(size)] for i in range(size)]
    rhs = [sum(v[i] * y for v, (_, y) in zip(vectors, rows)) for i in range(size)]
    return solve(gram, rhs)


def predict(coefficients, n, model):
    return max(0.0, min(1.0, sum(c * x for c, x in zip(coefficients, basis(n, model)))))


def evaluate(rows):
    train = [(n, y) for n, y in rows if n <= 100]
    test = [(n, y) for n, y in rows if n >= 105]
    cv = {}
    for model in MODELS:
        cv[model] = sum(
            (predict(fit(train[:i] + train[i + 1 :], model), n, model) - y) ** 2
            for i, (n, y) in enumerate(train)
        )
    chosen = min(MODELS, key=lambda m: (cv[m], MODELS.index(m)))
    coeffs = fit(train, chosen)
    predictions = [predict(coeffs, n, chosen) for n, _ in test]
    actual = [y for _, y in test]
    mae = sum(abs(y - p) for y, p in zip(actual, predictions)) / len(test)
    midpoint_mae = sum(abs(y - 0.5) for y in actual) / len(test)
    hits = sum(abs(y - p) <= 0.05 for y, p in zip(actual, predictions))
    return {
        "model": chosen, "training_cv_sse": cv,
        "holdout_actual": actual, "holdout_predictions": predictions,
        "holdout_mae": mae, "midpoint_mae": midpoint_mae,
        "gain_over_midpoint_mae": midpoint_mae - mae,
        "within_five_percent_hits": hits,
    }


def main():
    puzzles = sorted(
        (p for p in load_puzzles() if p.private_key and 67 <= p.number <= 135),
        key=lambda p: p.number,
    )
    assert len(puzzles) == 17
    def offset(p, key):
        return (key - p.range_min) / (p.range_max - p.range_min + 1)
    actual_rows = [(p.number, offset(p, int(p.private_key, 16))) for p in puzzles]
    actual = evaluate(actual_rows)
    rng = random.Random(SEED)
    gains = []
    hits = []
    for _ in range(REPS):
        rows = [(p.number, offset(p, rng.randrange(p.range_min, p.range_max + 1))) for p in puzzles]
        result = evaluate(rows)
        gains.append(result["gain_over_midpoint_mae"])
        hits.append(result["within_five_percent_hits"])
    actual["control_p_gain_ge_actual"] = (1 + sum(x >= actual["gain_over_midpoint_mae"] for x in gains)) / (REPS + 1)
    actual["control_p_hits_ge_actual"] = (1 + sum(x >= actual["within_five_percent_hits"] for x in hits)) / (REPS + 1)
    actual["control_mean_gain"] = sum(gains) / REPS
    actual["control_mean_hits"] = sum(hits) / REPS
    output = {
        "training_tiers": [p.number for p in puzzles if p.number <= 100],
        "holdout_tiers": [p.number for p in puzzles if p.number >= 105],
        "candidate_models": MODELS, "selection": "training-only leave-one-out squared error",
        "control": "uniform random key in each same tier; entire model-selection pipeline replayed",
        "seed": SEED, "control_repetitions": REPS, "result": actual,
    }
    OUT.write_text(json.dumps(output, indent=2) + "\n")
    print("model", actual["model"], "MAE", round(actual["holdout_mae"], 4),
          "midpoint MAE", round(actual["midpoint_mae"], 4))
    print("gain", round(actual["gain_over_midpoint_mae"], 4),
          "control p", round(actual["control_p_gain_ge_actual"], 4))
    print("5% hits", actual["within_five_percent_hits"],
          "control p", round(actual["control_p_hits_ge_actual"], 4))
    print(OUT)


if __name__ == "__main__":
    main()
