"""Tests for the additive Bitsavers methods registry."""

from __future__ import annotations

from kangaroo_solver.bitsavers_methods import (
    ALL_METHOD_IDS,
    METHOD_REGISTRY,
    all_possible_regressions_r2,
    birthday_dp_collision,
    birthday_corpus_table,
    dp_hash_probe_model,
    interval_arithmetic_r2_window,
    karatsuba_strassen_cost,
    list_methods,
    svd_least_squares_r2,
    urand_jump_table,
    von_neumann_rejection_r2,
)
from kangaroo_solver.ctheory import decompose_level1, puzzle_bounded_d1
from kangaroo_solver.puzzle_db import load_puzzles


def test_registry_complete_and_references():
    assert set(METHOD_REGISTRY) == set(ALL_METHOD_IDS)
    assert len(list_methods()) == 8
    assert all(spec.bitsavers_url.endswith(".pdf") for spec in METHOD_REGISTRY.values())
    assert {spec.tier for spec in METHOD_REGISTRY.values()} == {"I", "II", "III"}


def test_dp_probe_model_fixed_seed():
    result = dp_hash_probe_model(seed=7, entries=96)
    assert len(result["rows"]) == 3
    assert all(row["predicted_successful"] > 1 for row in result["rows"])
    assert all(row["measured_successful"] > 0 for row in result["rows"])


def test_birthday_collision_fixed_seed():
    result = birthday_dp_collision(seed=11, trials=500, slots=256)
    assert result["expected"] > 0
    assert result["relative_error"] < 0.2


def test_birthday_table_uses_bounded_d1_width():
    puzzle = next(p for p in load_puzzles() if p.private_key)
    row = birthday_corpus_table(puzzle.number)[0]
    r1, c1, _ = decompose_level1(int(puzzle.private_key, 16))
    lo, hi = puzzle_bounded_d1(r1, c1, puzzle.range_min, puzzle.range_max)
    assert row["n"] == puzzle.number
    assert row["leaf_width"] == hi - lo + 1


def test_jump_table_and_interval_numeric_checks():
    jumps = urand_jump_table(width=1 << 12)
    assert jumps["target_mean"] == 32
    assert jumps["lcg_mean"] > 0
    interval = interval_arithmetic_r2_window(105)
    assert interval["enclosure_lo"] < interval["enclosure_hi"]
    assert interval["anchor_integer_exact"] is True
    assert interval["half_width_fraction_of_band"] < 1e-6
    assert interval["anchor_crosscheck"]["mismatches"] == []
    assert interval["anchor_crosscheck"]["levels"] == [3, 4, 5, 6, 7, 8]
    assert interval["anchor_crosscheck"]["n_range"] == [1, 160]
    assert jumps["IA"] % 8 == 5
    assert jumps["IC"] % 2 == 1
    assert jumps["S"] == 0.5 / jumps["HALFM"]
    assert "selection_uniformity" not in jumps


def test_regression_and_svd_reports():
    subsets = all_possible_regressions_r2(min_n=95, top=3)
    assert subsets["subsets_evaluated"] == 511
    assert subsets["best_subsets"]
    svd = svd_least_squares_r2(min_n=95)
    assert svd["condition_number"] > 1
    assert svd["strict_pre_target_loo_mape"] >= 0
    assert svd["coefficient_max_relative_difference"] < 1e-9


def test_exploratory_and_cost_reports():
    rejection = von_neumann_rejection_r2(seed=17, samples=100)
    assert 0 < rejection["acceptance_rate"] <= 1
    assert 0 <= rejection["ks_statistic"] <= 1
    cost = karatsuba_strassen_cost()
    assert cost["pays_off_at_4x64"] is False
