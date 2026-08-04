#!/usr/bin/env python3
"""Leakage-controlled LOO comparison of the FUSED R2 predictor components."""

from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory import (  # noqa: E402
    _interval_blend_alpha,
    _interval_ensemble_weights,
    _interval_predict_from_cache,
    _solved_r2_by_n,
)

MIN_N = 67
INTERVAL_MIN_N = 40
N9_MIN_N = 60


def _gap_predict(
    n: int,
    interval: int,
    train: dict[int, int],
) -> float | None:
    ref = train.get(n - interval)
    base = train.get(n - 2 * interval)
    if ref is None or base is None or base == 0:
        return None
    return ref * (ref / base)


def _linreg_predict(n: int, train: dict[int, int]) -> float | None:
    points = [(float(k), math.log2(v)) for k, v in sorted(train.items()) if v > 0]
    if not points:
        return None
    if len(points) == 1:
        return 2 ** points[0][1]
    x_bar = statistics.mean(x for x, _ in points)
    y_bar = statistics.mean(y for _, y in points)
    denom = sum((x - x_bar) ** 2 for x, _ in points)
    slope = (
        sum((x - x_bar) * (y - y_bar) for x, y in points) / denom
        if denom
        else 0.0
    )
    intercept = y_bar - slope * x_bar
    return 2 ** (slope * n + intercept)


def _pn_weighted_predict(n: int) -> float:
    return 2 ** ((n - 1) / 9)


def _n9_offset_predict(
    n: int,
    train: dict[int, int],
    min_n: int = N9_MIN_N,
) -> float | None:
    offsets = [
        k / 9 - math.log2(v)
        for k, v in train.items()
        if min_n <= k and v > 0
    ]
    if not offsets:
        return None
    return 2 ** (n / 9 - statistics.mean(offsets))


def _interval_predict(
    n: int,
    train: dict[int, int],
    intervals: tuple[int, ...],
    weights: tuple[float, ...],
) -> float | None:
    numerator = 0.0
    denominator = 0.0
    for interval, weight in zip(intervals, weights):
        prediction = _interval_predict_from_cache(
            n, interval, train, INTERVAL_MIN_N,
        )
        if prediction is not None:
            numerator += weight * prediction
            denominator += weight
    return numerator / denominator if denominator else None


def _predictions(
    n: int,
    train: dict[int, int],
    intervals: tuple[int, ...],
    weights: tuple[float, ...],
    alpha_old: float,
    alpha_new: float,
) -> dict[str, float | None]:
    gap5 = _gap_predict(n, 5, train)
    gap15 = _gap_predict(n, 15, train)
    linreg = _linreg_predict(n, train)
    pn = _pn_weighted_predict(n)
    n9 = _n9_offset_predict(n, train)
    interval = _interval_predict(n, train, intervals, weights)

    old_parts = [p for p in (gap5, gap15, linreg, pn) if p is not None]
    plus_n9_parts = [*old_parts, *([n9] if n9 is not None else [])]
    mean_old = statistics.mean(old_parts) if old_parts else None
    mean_plus_n9 = statistics.mean(plus_n9_parts) if plus_n9_parts else None
    pruned_parts = [p for p in (gap5, gap15, pn, n9) if p is not None]
    high_n_baseline = statistics.mean(pruned_parts) if pruned_parts else None
    blend_old = (
        (1 - alpha_old) * mean_old + alpha_old * interval
        if mean_old is not None and interval is not None
        else mean_old
    )
    blend_current = (
        (1 - alpha_old) * mean_plus_n9 + alpha_old * interval
        if mean_plus_n9 is not None and interval is not None
        else mean_plus_n9
    )
    blend_current_pruned = (
        (1 - alpha_new) * high_n_baseline + alpha_new * interval
        if high_n_baseline is not None and interval is not None
        else high_n_baseline
    )
    return {
        "gap5": gap5,
        "gap15": gap15,
        "linreg": linreg,
        "pn_weighted": pn,
        "n9_offset": n9,
        "interval_ensemble": interval,
        "mean_old": mean_old,
        "mean_plus_n9": mean_plus_n9,
        "blend_old": blend_old,
        "blend_current": blend_current,
        "blend_current_pruned": blend_current_pruned,
    }


def _metrics(
    rows: list[tuple[int, dict[str, float | None]]],
    config: str,
    min_n: int | None = None,
) -> tuple[int, float, float]:
    errors = [
        (predictions[config] / true_r2) - 1
        for n, predictions, true_r2 in (
            (n, predictions, _solved_r2_by_n()[n])
            for n, predictions in rows
        )
        if (min_n is None or n >= min_n)
        and predictions.get(config) is not None
    ]
    if not errors:
        return 0, float("nan"), float("nan")
    return len(errors), statistics.mean(abs(e) for e in errors), statistics.mean(errors)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:,.1f}"


def _interval_prediction(
    n: int,
    train: dict[int, int],
    intervals: tuple[int, ...],
    weights: tuple[float, ...],
) -> float | None:
    return _interval_predict(n, train, intervals, weights)


def main() -> int:
    cache = _solved_r2_by_n()
    targets = sorted(n for n in cache if n >= MIN_N)
    intervals, weights = _interval_ensemble_weights()
    # Value reported by this harness before the high-N baseline pruning change.
    alpha_old = 0.73
    alpha_new = _interval_blend_alpha()
    rows: list[tuple[int, dict[str, float | None]]] = []
    for n in targets:
        train = {k: v for k, v in cache.items() if k < n}
        rows.append((
            n,
            _predictions(
                n, train, intervals, weights, alpha_old, alpha_new,
            ),
        ))

    configs = list(rows[0][1])
    configs.sort(key=lambda name: _metrics(rows, name)[1])
    print("LOO FUSED R2 comparison")
    print(
        f"Targets: {len(targets)} solved keys, n={targets[0]}..{targets[-1]}; "
        f"intervals={intervals}; alpha_old={alpha_old:.2f}; "
        f"alpha_new={alpha_new:.2f}"
    )
    print(
        "Caveat: interval weights and blend alpha are calibrated on the full "
        "solved cache; component predictions use strictly prior training keys."
    )
    print()
    print(
        "| Config | All n count | All MAE | All mean signed | "
        "n≥120 count | n≥120 MAE | n≥120 mean signed |"
    )
    print(
        "|--------|------------:|--------:|----------------:|"
        "-------------:|------------:|------------------:|"
    )
    for config in configs:
        count, mae, signed = _metrics(rows, config)
        count_hi, mae_hi, signed_hi = _metrics(rows, config, min_n=120)
        print(
            f"| `{config}` | {count} | {mae:.4f} | {signed:+.4f} | "
            f"{count_hi} | {mae_hi:.4f} | {signed_hi:+.4f} |"
        )

    print()
    print("n=140 predictions trained on all solved keys < 140:")
    train_140 = {k: v for k, v in cache.items() if k < 140}
    predictions_140 = _predictions(
        140, train_140, intervals, weights, alpha_old, alpha_new,
    )
    for config in configs:
        print(f"  {config:18s} {_fmt(predictions_140[config])}")

    def comparison(left: str, right: str, min_n: int | None = None) -> str:
        _, left_mae, left_signed = _metrics(rows, left, min_n)
        _, right_mae, right_signed = _metrics(rows, right, min_n)
        mae_word = "reduces" if right_mae < left_mae else "increases"
        bias_word = "reduces" if abs(right_signed) < abs(left_signed) else "increases"
        scope = "overall" if min_n is None else "n≥120"
        return (
            f"{scope}: {left}→{right} {mae_word} MAE "
            f"({left_mae:.4f}→{right_mae:.4f}) and {bias_word} "
            f"|mean signed error| ({abs(left_signed):.4f}→{abs(right_signed):.4f})"
        )

    print()
    print("Verdict:")
    print("  " + comparison("mean_old", "mean_plus_n9"))
    print("  " + comparison("blend_old", "blend_current"))
    print("  " + comparison("blend_current", "blend_current_pruned"))
    print("  " + comparison("mean_old", "mean_plus_n9", min_n=120))
    print("  " + comparison("blend_old", "blend_current", min_n=120))
    print("  " + comparison("blend_current", "blend_current_pruned", min_n=120))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
