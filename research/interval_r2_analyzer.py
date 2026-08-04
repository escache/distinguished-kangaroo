#!/usr/bin/env python3
"""Analyze R2 interval-pair ratios and quantify their predictive accuracy.

Outputs:
- per-interval geomean ratios and error stats
- accuracy split by starting puzzle tier
- R2 predictions for unsolved #135-#160 from the nearest solved index within 16
"""

from __future__ import annotations

import argparse
import functools
import math
import statistics
from collections import defaultdict

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.puzzle_db import load_puzzles


@functools.lru_cache(maxsize=1)
def solved_r2_by_n() -> dict[int, int]:
    out: dict[int, int] = {}
    for p in load_puzzles():
        if not p.private_key:
            continue
        r1, _, _ = decompose_level1(int(p.private_key, 16))
        r2, _, _ = decompose_level2(r1)
        if r2 > 0:
            out[p.number] = r2
    return out


def interval_geomean_ratio(interval: int, min_n: int) -> float:
    cache = solved_r2_by_n()
    ratios = [
        cache[n] / cache[n - interval]
        for n in sorted(cache)
        if n >= min_n
        and (n - interval) in cache
        and cache[n - interval] > 0
        and cache[n] > 0
    ]
    if not ratios:
        return 1.0
    return math.exp(sum(math.log(r) for r in ratios) / len(ratios))


def error_stats(interval: int, min_n: int, max_n: int | None = None) -> dict:
    cache = solved_r2_by_n()
    ratio = interval_geomean_ratio(interval, min_n)
    errors: list[float] = []
    rel_errors: list[float] = []
    for n in sorted(cache):
        target = n + interval
        if target not in cache:
            continue
        if n < min_n:
            continue
        if max_n is not None and target > max_n:
            continue
        actual = cache[target]
        pred = cache[n] * ratio
        re = (pred - actual) / actual
        errors.append(pred - actual)
        rel_errors.append(re)
    if not rel_errors:
        return {"mape": None, "rmse": None, "bias": None, "n": 0}
    mape = sum(abs(e) for e in rel_errors) / len(rel_errors) * 100
    rmse = math.sqrt(sum(e * e for e in rel_errors) / len(rel_errors)) * 100
    bias = sum(rel_errors) / len(rel_errors) * 100
    return {"mape": mape, "rmse": rmse, "bias": bias, "n": len(rel_errors)}


def predict_unsolved(targets: list[int], min_n: int) -> dict[int, dict]:
    cache = solved_r2_by_n()
    all_solved = sorted(cache)
    out: dict[int, dict] = {}
    ratios_by_interval = {j: interval_geomean_ratio(j, min_n) for j in range(1, 17)}
    for t in targets:
        preds = []
        for j in range(1, 17):
            n = t - j
            if n in cache:
                preds.append(
                    {
                        "from_n": n,
                        "interval": j,
                        "r2": round(cache[n] * ratios_by_interval[j], 2),
                        "weight": j,  # prefer smaller intervals
                    }
                )
        if not preds:
            out[t] = {"r2": None, "predictions": []}
            continue
        weighted = sum(p["r2"] / p["weight"] for p in preds) / sum(1 / p["weight"] for p in preds)
        out[t] = {"r2": round(weighted, 2), "predictions": preds}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-n", type=int, default=40)
    ap.add_argument("--max-target-n", type=int, default=None)
    ap.add_argument("--predict", type=int, nargs="+", default=[135, 140, 145, 150, 155, 160])
    args = ap.parse_args()

    cache = solved_r2_by_n()
    print(f"Solved R2 cache: {len(cache)} puzzles")
    print(f"Per-interval geomean ratios (min_n={args.min_n}, max_target_n={args.max_target_n or 'none'}):\n")
    print(f"{'interval':>8} | {'ratio':>12} | {'MAPE%':>8} | {'RMSE%':>8} | {'bias%':>8} | {'n':>5}")
    print("-" * 66)
    for interval in range(1, 17):
        ratio = interval_geomean_ratio(interval, args.min_n)
        stats = error_stats(interval, args.min_n, args.max_target_n)
        if stats["n"]:
            print(
                f"{interval:>8} | {ratio:>12.6f} | {stats['mape']:>8.2f} | "
                f"{stats['rmse']:>8.2f} | {stats['bias']:>8.2f} | {stats['n']:>5}"
            )
        else:
            print(f"{interval:>8} | {ratio:>12.6f} | no data")

    print("\nPredictions for unsolved pubkey tiers:\n")
    preds = predict_unsolved(args.predict, args.min_n)
    for t, data in preds.items():
        print(f"#{t}: predicted R2 = {data['r2']}")
        for p in data["predictions"]:
            print(f"    from #{p['from_n']} +{p['interval']:2d} -> {p['r2']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
