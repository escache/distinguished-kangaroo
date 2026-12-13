"""Exact scalar coverage of the historical gap-5 R2 predictor for #71/#140.

Run: python3 -m research.analysis.r2_window_target_audit_20261020
"""

import json
from fractions import Fraction
from pathlib import Path

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.puzzle_db import load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "r2_window_target_audit_20261020.json"
WINDOW = Fraction(2, 100)


def r2(key):
    return decompose_level2(decompose_level1(key)[0])[0]


def ceil_fraction(value):
    return -(-value.numerator // value.denominator)


def floor_fraction(value):
    return value.numerator // value.denominator


def first_key_with_r2_at_least(start, stop, threshold):
    left, right = start, stop + 1
    while left < right:
        middle = (left + right) // 2
        if r2(middle) < threshold:
            left = middle + 1
        else:
            right = middle
    return left


def analyze(p, solved_r2):
    n = p.number
    estimate = Fraction(solved_r2[n - 5] ** 2, solved_r2[n - 10])
    low_r2 = ceil_fraction(estimate * (1 - WINDOW))
    high_r2 = floor_fraction(estimate * (1 + WINDOW))
    first = first_key_with_r2_at_least(p.range_min, p.range_max, low_r2)
    after = first_key_with_r2_at_least(p.range_min, p.range_max, high_r2 + 1)
    # Independent exact identity: R2(k) = floor(k^(1/9)).
    assert first == max(p.range_min, low_r2**9)
    assert after == min(p.range_max + 1, (high_r2 + 1) ** 9)
    width = after - first
    total = p.range_max - p.range_min + 1
    assert 0 <= width <= total
    if width:
        assert r2(first) >= low_r2 and r2(after - 1) <= high_r2
    result = {
        "n": n, "source_tiers": [n - 10, n - 5],
        "estimate_fraction": [estimate.numerator, estimate.denominator],
        "r2_window": [low_r2, high_r2],
        "scalar_interval": [hex(first), hex(after - 1)] if width else None,
        "scalar_width": width, "total_width": total,
        "coverage_fraction": [width, total], "coverage_float": width / total,
    }
    if p.private_key:
        actual = int(p.private_key, 16)
        result["actual_r2"] = r2(actual)
        result["hit"] = first <= actual < after
    return result


def poisson_binomial_tail(probabilities, hits):
    distribution = [1.0] + [0.0] * len(probabilities)
    for p in probabilities:
        nxt = [0.0] * len(distribution)
        for j in range(len(probabilities)):
            nxt[j] += distribution[j] * (1 - p)
            nxt[j + 1] += distribution[j] * p
        distribution = nxt
    return sum(distribution[hits:])


def main():
    puzzles = {p.number: p for p in load_puzzles()}
    solved_r2 = {n: r2(int(p.private_key, 16)) for n, p in puzzles.items() if p.private_key}
    backtest = [analyze(puzzles[n], solved_r2) for n in range(95, 136, 5)]
    targets = [analyze(puzzles[n], solved_r2) for n in (71, 140)]
    hits = sum(row["hit"] for row in backtest)
    expected = sum(row["coverage_float"] for row in backtest)
    tail = poisson_binomial_tail([row["coverage_float"] for row in backtest], hits)
    result = {
        "model": "R2(N) = R2(N-5)^2 / R2(N-10)",
        "window": "inclusive integer R2 values within plus/minus 2% of rational estimate",
        "backtest": backtest, "targets": targets,
        "backtest_hits": hits, "backtest_total": len(backtest),
        "uniform_expected_hits_from_exact_scalar_coverage": expected,
        "uniform_poisson_binomial_tail_ge_observed": tail,
        "caveat": "Retrospective model family examined in prior research; tail is descriptive, not a prospective significance claim.",
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print("backtest", hits, "/", len(backtest), "expected", round(expected, 3), "null tail", round(tail, 3))
    for row in targets:
        print(row["n"], "R2 window", row["r2_window"], "scalar coverage", round(row["coverage_float"], 4))
    print(OUT)


if __name__ == "__main__":
    main()
