"""Tests for the provable layer under C-Theory (papers/ctheory_arithmetic.tex)."""

from __future__ import annotations

import random

import pytest

from kangaroo_solver.ctheory import decompose_full, decompose_level1, decompose_level2
from kangaroo_solver.ctheory_arithmetic import (
    anchor_break_point,
    anchor_formula,
    anchor_information_bits,
    anchor_miss_fraction,
    anchor_value_count,
    chi_square_p,
    coeff_upper_bound,
    cubic_digits,
    iroot,
    ks_uniform,
    log2_int,
    required_prior_exponent,
    slot_budget,
    top_coeff_density,
    tower_anchor,
    tower_anchor_closed_form,
    tower_cost_exponent,
)
from kangaroo_solver.puzzle_db import load_puzzles

SEED = 20260730


def solved_keys() -> list[tuple[int, int]]:
    return [(p.number, int(p.private_key, 16)) for p in load_puzzles() if p.private_key]


# --- iroot ---------------------------------------------------------------


@pytest.mark.parametrize("k", [1, 2, 3, 5, 9, 27])
def test_iroot_brackets_the_root(k):
    rng = random.Random(SEED)
    for _ in range(200):
        n = rng.getrandbits(rng.randint(1, 200))
        r = iroot(n, k)
        assert r**k <= n < (r + 1) ** k


def test_iroot_exact_on_perfect_powers():
    for base in (2, 3, 5, 7, 31, 10**6):
        for k in (2, 3, 9, 27):
            assert iroot(base**k, k) == base
            assert iroot(base**k - 1, k) == base - 1


def test_iroot_rejects_bad_arguments():
    with pytest.raises(ValueError):
        iroot(10, 0)
    with pytest.raises(ValueError):
        iroot(-1, 3)


def test_log2_int_matches_float_for_small_values():
    import math

    for x in (1, 2, 3, 1023, 2**60 + 7):
        assert log2_int(x) == pytest.approx(math.log2(x), rel=1e-12)
    assert log2_int(1 << 500) == pytest.approx(500.0)


# --- Theorem 1: digit bounds ---------------------------------------------


def test_cubic_digits_roundtrip_and_bounds():
    rng = random.Random(SEED + 1)
    for _ in range(2_000):
        v = rng.getrandbits(rng.randint(1, 160)) + 1
        d = cubic_digits(v)
        assert d.reconstruct() == v
        assert 0 <= d.coeff <= coeff_upper_bound(d.anchor)
        assert 0 <= d.rest < d.anchor**2


def test_cubic_digits_zero():
    d = cubic_digits(0)
    assert (d.anchor, d.coeff, d.rest) == (0, 0, 0)
    assert d.reconstruct() == 0


def test_coeff_bound_is_three_from_anchor_four():
    assert [coeff_upper_bound(a) for a in (1, 2, 3)] == [6, 4, 4]
    for a in (4, 5, 17, 10**9, 2**44):
        assert coeff_upper_bound(a) == 3


def test_coeff_bound_is_tight():
    """The largest key in each cube band realises the bound."""
    for a in (1, 2, 3, 4, 5, 40, 1_000):
        top = (a + 1) ** 3 - 1
        assert cubic_digits(top).coeff == coeff_upper_bound(a)


def test_top_coeff_density_decays_like_one_over_anchor():
    for a in (100, 1_000, 10**6):
        assert top_coeff_density(a) == pytest.approx(1 / a, rel=0.02)


def test_corpus_coefficients_obey_the_arithmetic_bound():
    for _n, k in solved_keys():
        r1, c1, _ = decompose_level1(k)
        r2, c2, _ = decompose_level2(r1)
        assert c1 <= coeff_upper_bound(r1)
        assert c2 <= coeff_upper_bound(r2)


def test_high_tier_small_coefficient_law_is_expected_from_arithmetic():
    """C in {0,1,2} for N>=67 is what uniform integers already predict."""
    expected = sum(
        top_coeff_density(decompose_full(k).r1) + top_coeff_density(decompose_full(k).r2)
        for n, k in solved_keys()
        if n >= 67
    )
    assert expected < 0.1


# --- Theorem 2: nested radicals ------------------------------------------


def test_nested_radicals_collapse():
    rng = random.Random(SEED + 2)
    for _ in range(300):
        k = rng.getrandbits(rng.randint(1, 256)) + 1
        for level in range(1, 7):
            assert tower_anchor(k, level) == tower_anchor_closed_form(k, level)


def test_tower_matches_ctheory_decomposition_on_corpus():
    for _n, k in solved_keys():
        d = decompose_full(k)
        assert d.r1 == tower_anchor_closed_form(k, 1)
        assert d.r2 == tower_anchor_closed_form(k, 2)
        assert d.s3 == tower_anchor_closed_form(k, 3)
        assert d.s4 == tower_anchor_closed_form(k, 4)
        assert d.s5 == tower_anchor_closed_form(k, 5)


# --- Theorem 3: anchor exactness -----------------------------------------


def test_anchor_formula_is_a_lower_bound():
    for n, k in solved_keys():
        for level in (3, 4, 5, 6, 7, 8):
            assert tower_anchor_closed_form(k, level) >= anchor_formula(n, level)


def test_anchor_miss_criterion_on_corpus():
    for n, k in solved_keys():
        for level in (3, 4, 5, 6, 7, 8):
            miss = tower_anchor_closed_form(k, level) != anchor_formula(n, level)
            assert miss == (k >= anchor_break_point(n, level))


def test_n63_anchor_miss_is_the_27th_power_of_five():
    assert anchor_formula(63, 3) == 4
    assert anchor_break_point(63, 3) == 5**27
    assert 2**62 < 5**27 < 2**63
    assert anchor_miss_fraction(63, 3) == pytest.approx(0.3844, abs=1e-4)


def test_deep_anchors_are_exact_for_every_key_in_tier():
    for n in (67, 100, 130, 135, 160):
        for level in (4, 5, 6, 7, 8):
            assert anchor_miss_fraction(n, level) == 0.0


def test_anchor_information_collapses_with_depth():
    assert anchor_value_count(135, 2) == 2429
    assert anchor_value_count(135, 3) == 1
    for level in (3, 4, 5):
        assert anchor_information_bits(135, level) == 0.0
    assert anchor_information_bits(135, 1) > 42


def test_feasible_r2_lattice_is_the_level2_anchor_range():
    from kangaroo_solver.research import enumerate_feasible_r2_lattice

    for n in (130, 135):
        lo, hi = 1 << (n - 1), (1 << n) - 1
        assert set(enumerate_feasible_r2_lattice(n)) == set(
            range(iroot(lo, 9), iroot(hi, 9) + 1)
        )


# --- Theorem 4: slot budget ----------------------------------------------


def test_slot_budget_overhead_matches_closed_form():
    for n in (67, 100, 130, 135, 160):
        b = slot_budget(n)
        assert b.tower_ops_log2 > b.plain_kangaroo_ops_log2
        assert b.overhead_log2 == pytest.approx((n - 1) / 6, abs=0.5)
        assert b.required_prior_bits == pytest.approx((n - 1) / 6, abs=0.5)


def test_slot_budget_135_headline_numbers():
    b = slot_budget(135)
    assert b.anchor_lo == iroot(1 << 134, 3)
    assert b.tower_ops_log2 == pytest.approx(90.06, abs=0.05)
    assert b.plain_kangaroo_ops_log2 == pytest.approx(68.06, abs=0.05)
    assert b.affordable_slots_log2 == pytest.approx(22.33, abs=0.05)


def test_radix_exponents_and_monotonicity():
    assert tower_cost_exponent(3) == pytest.approx(2 / 3)
    assert required_prior_exponent(3) == pytest.approx(1 / 6)
    prev = 1.0
    for b in (2, 3, 4, 5, 8, 16):
        e = tower_cost_exponent(b)
        assert 0.5 < e < prev
        prev = e
        assert e - 0.5 == pytest.approx(required_prior_exponent(b))


def test_higher_radix_towers_are_cheaper_than_cubic():
    cubic = slot_budget(135, 3).tower_ops_log2
    for b in (4, 5, 8):
        assert slot_budget(135, b).tower_ops_log2 < cubic


# --- goodness of fit ------------------------------------------------------


def test_ks_accepts_uniform_and_rejects_skew():
    rng = random.Random(SEED + 3)
    uniform = [rng.random() for _ in range(500)]
    _, p_uniform = ks_uniform(uniform)
    assert p_uniform > 0.05
    skewed = [rng.random() ** 3 for _ in range(500)]
    _, p_skewed = ks_uniform(skewed)
    assert p_skewed < 0.001


def test_ks_empty_sample():
    assert ks_uniform([]) == (0.0, 1.0)


def test_chi_square_p_known_values():
    assert chi_square_p(0.0, 2) == 1.0
    assert chi_square_p(2.0, 2) == pytest.approx(0.367879, rel=1e-5)
    assert chi_square_p(3.841, 1) == pytest.approx(0.05, abs=2e-4)
    assert chi_square_p(7.815, 3) == pytest.approx(0.05, abs=2e-4)
    assert chi_square_p(9.488, 4) == pytest.approx(0.05, abs=2e-4)
    with pytest.raises(ValueError):
        chi_square_p(1.0, 0)


def test_corpus_digits_are_not_distinguishable_from_uniform():
    samples = {"d1": [], "delta2": []}
    for n, k in solved_keys():
        if n < 20:
            continue
        d = decompose_full(k)
        samples["d1"].append(d.d1 / (d.r1 * d.r1))
        samples["delta2"].append(d.delta2 / (d.r2 * d.r2))
    for sample in samples.values():
        _, p = ks_uniform(sample)
        assert p > 0.01
