#!/usr/bin/env python3
"""Compare R2 predictors for the puzzle sequence.

Predictors evaluated with strict LOOCV: each target N is predicted using only
solved puzzles with index < N.  We report MAPE/RMSE over solved targets and
R2 forecasts for the unsolved pubkey tiers #140-#160.
"""

from __future__ import annotations

import argparse
import math
import statistics
from collections import defaultdict
from typing import Callable

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.puzzle_db import load_puzzles


def solved_r2s() -> dict[int, int]:
    out: dict[int, int] = {}
    for p in load_puzzles():
        if not p.private_key:
            continue
        r1, _, _ = decompose_level1(int(p.private_key, 16))
        r2, _, _ = decompose_level2(r1)
        if r2 > 0:
            out[p.number] = r2
    return out


def r2_gap5(cache: dict[int, int], n: int) -> float | None:
    if (n - 5) in cache and (n - 10) in cache and cache[n - 10] != 0:
        return cache[n - 5] * cache[n - 5] / cache[n - 10]
    return None


def r2_gap10(cache: dict[int, int], n: int) -> float | None:
    if (n - 10) in cache and (n - 20) in cache and cache[n - 20] != 0:
        return cache[n - 10] * cache[n - 10] / cache[n - 20]
    return None


def r2_gap15(cache: dict[int, int], n: int) -> float | None:
    if (n - 15) in cache and (n - 30) in cache and cache[n - 30] != 0:
        return cache[n - 15] * cache[n - 15] / cache[n - 30]
    return None


def interval_ratios(cache: dict[int, int], max_n: int, min_n: int = 1) -> dict[int, float]:
    ratios: dict[int, list[float]] = defaultdict(list)
    for n in sorted(cache):
        if n > max_n:
            continue
        for j in range(1, 17):
            prev = n - j
            if prev in cache and prev >= min_n and cache[prev] > 0:
                ratios[j].append(cache[n] / cache[prev])
    out: dict[int, float] = {}
    for j, rs in ratios.items():
        out[j] = math.exp(sum(math.log(r) for r in rs) / len(rs))
    return out


def interval_weighted(cache: dict[int, int], n: int, min_n: int = 1) -> float | None:
    ratios = interval_ratios(cache, n - 1, min_n)
    preds = []
    weights = []
    for j in range(1, 17):
        prev = n - j
        if prev in cache and j in ratios:
            preds.append(cache[prev] * ratios[j])
            weights.append(1.0 / j)
    if not preds:
        return None
    return sum(p * w for p, w in zip(preds, weights)) / sum(weights)


def log_linear(cache: dict[int, int], n: int, min_n: int = 1) -> float | None:
    pts = [(x, math.log(cache[x])) for x in sorted(cache) if x < n and x >= min_n]
    if len(pts) < 2:
        return None
    xs = [x for x, _ in pts]
    ys = [y for _, y in pts]
    mx = statistics.mean(xs)
    my = statistics.mean(ys)
    b1 = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x in xs)
    b0 = my - b1 * mx
    return math.exp(b0 + b1 * n)


def linreg_builtin(_cache: dict[int, int], n: int) -> float:
    return 2 ** (0.1115 * n - 0.0871)


def pn_weighted(_cache: dict[int, int], n: int) -> float:
    return 2 ** ((n - 1) / 9)


def n_over_9(_cache: dict[int, int], n: int) -> float:
    """Theoretical upper bound R2 ~ 2^(N/9) (matches the user's ceiling line)."""
    return 2 ** (n / 9)


def n_over_9_offset_high(cache: dict[int, int], n: int) -> float | None:
    """2^(N/9) minus the mean high-N offset from solved puzzles before N."""
    offsets = [
        x / 9 - math.log2(cache[x])
        for x in sorted(cache)
        if x < n and x >= 100
    ]
    if not offsets:
        return None
    return 2 ** (n / 9 - statistics.mean(offsets))


def n_over_9_offset_per_min(cache: dict[int, int], n: int, min_n: int = 60) -> float | None:
    """2^(N/9) minus the mean offset over solved puzzles with index >= min_n before N."""
    offsets = [
        x / 9 - math.log2(cache[x])
        for x in sorted(cache)
        if x < n and x >= min_n
    ]
    if not offsets:
        return None
    return 2 ** (n / 9 - statistics.mean(offsets))


def n_over_9_offset_per_mod9(cache: dict[int, int], n: int, min_n: int = 60) -> float | None:
    """2^(N/9) minus the mean offset for puzzles sharing the same N mod 9 class."""
    offsets = [
        x / 9 - math.log2(cache[x])
        for x in sorted(cache)
        if x < n and x >= min_n and x % 9 == n % 9
    ]
    if not offsets:
        return None
    return 2 ** (n / 9 - statistics.mean(offsets))


def fused_predict(cache: dict[int, int], n: int) -> float | None:
    preds: list[float] = []
    g5 = r2_gap5(cache, n)
    if g5 is not None:
        preds.append(g5)
    g15 = r2_gap15(cache, n)
    if g15 is not None:
        preds.append(g15)
    preds.append(linreg_builtin(cache, n))
    preds.append(pn_weighted(cache, n))
    if not preds:
        return None
    return sum(preds) / len(preds)


Predictor = Callable[[dict[int, int], int], float | None]

PREDICTORS: dict[str, Predictor] = {
    "gap5": r2_gap5,
    "gap10": r2_gap10,
    "gap15": r2_gap15,
    "interval_all": lambda c, n: interval_weighted(c, n, min_n=1),
    "interval_high": lambda c, n: interval_weighted(c, n, min_n=100),
    "loglin_all": lambda c, n: log_linear(c, n, min_n=1),
    "loglin_high": lambda c, n: log_linear(c, n, min_n=100),
    "linreg": linreg_builtin,
    "pn_weighted": pn_weighted,
    "n/9": n_over_9,
    "n/9_offset_high": n_over_9_offset_high,
    "n/9_offset_min60": lambda c, n: n_over_9_offset_per_min(c, n, min_n=60),
    "n/9_offset_min80": lambda c, n: n_over_9_offset_per_min(c, n, min_n=80),
    "n/9_offset_min100": lambda c, n: n_over_9_offset_per_min(c, n, min_n=100),
    "n/9_mod9_min60": lambda c, n: n_over_9_offset_per_mod9(c, n, min_n=60),
    "n/9_mod9_min80": lambda c, n: n_over_9_offset_per_mod9(c, n, min_n=80),
    "n/9_mod9_min100": lambda c, n: n_over_9_offset_per_mod9(c, n, min_n=100),
    "fused": fused_predict,
}


def evaluate(cache: dict[int, int], min_eval_n: int = 1) -> dict[str, dict]:
    results: dict[str, dict] = {name: {"mape": [], "rmse": [], "bias": []} for name in PREDICTORS}
    for n in sorted(cache):
        if n < min_eval_n:
            continue
        actual = cache[n]
        for name, fn in PREDICTORS.items():
            pred = fn(cache, n)
            if pred is None:
                continue
            re = (pred - actual) / actual
            results[name]["mape"].append(abs(re))
            results[name]["rmse"].append(re * re)
            results[name]["bias"].append(re)
    out: dict[str, dict] = {}
    for name, stats in results.items():
        if not stats["mape"]:
            out[name] = {"mape": None, "rmse": None, "bias": None, "n": 0}
            continue
        n = len(stats["mape"])
        out[name] = {
            "mape": sum(stats["mape"]) / n * 100,
            "rmse": math.sqrt(sum(stats["rmse"]) / n) * 100,
            "bias": sum(stats["bias"]) / n * 100,
            "n": n,
        }
    return out


def forecast(cache: dict[int, int], targets: list[int]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for n in targets:
        preds = {name: fn(cache, n) for name, fn in PREDICTORS.items()}
        preds = {k: int(round(v)) if v is not None else None for k, v in preds.items()}
        out[n] = preds
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-min-n", type=int, default=60)
    ap.add_argument("--targets", type=int, nargs="+", default=[140, 145, 150, 155, 160])
    args = ap.parse_args()

    cache = solved_r2s()
    print(f"Solved R2 cache: {len(cache)} puzzles")
    print(f"\nLOOCV accuracy for targets N >= {args.eval_min_n}:\n")
    print(f"{'predictor':<18} | {'MAPE%':>8} | {'RMSE%':>8} | {'bias%':>8} | {'n':>5}")
    print("-" * 55)
    results = evaluate(cache, args.eval_min_n)
    for name, stats in results.items():
        if stats["n"]:
            print(
                f"{name:<18} | {stats['mape']:>8.2f} | {stats['rmse']:>8.2f} | "
                f"{stats['bias']:>8.2f} | {stats['n']:>5}"
            )
        else:
            print(f"{name:<18} | no data")

    print("\nForecasts for unsolved pubkey tiers:\n")
    preds = forecast(cache, args.targets)
    header = " | ".join(["puzzle"] + list(PREDICTORS))
    print(header)
    print("-" * len(header))
    for n, row in preds.items():
        print(" | ".join([f"#{n}"] + [str(row[name]) if row[name] is not None else "n/a" for name in PREDICTORS]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
