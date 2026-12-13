"""R2 coverage-window calibration: the true R2 must sit inside the window."""

from __future__ import annotations

from kangaroo_solver.ctheory import (
    _solved_r2_cache,
    r2_coverage_pct,
    r2_search_window_covered,
)


def test_coverage_pct_tiers():
    assert r2_coverage_pct(140) == 0.02
    assert r2_coverage_pct(95) == 0.02
    assert r2_coverage_pct(80) == 0.03


def test_high_n_window_covers_true_r2_loo():
    cache = _solved_r2_cache()
    checked = 0
    for n in sorted(cache):
        if n < 95:
            continue
        true = cache[n]
        _, lo, hi = r2_search_window_covered(n)
        assert lo <= true <= hi, f"N={n}: true R2 {true} not in [{lo}, {hi}]"
        checked += 1
    assert checked >= 8
