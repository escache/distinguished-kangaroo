"""Tests for the Klarner–Rivest (STAN-CS-72-263) growth-rate bound machinery."""

from __future__ import annotations

import math

import pytest

from kangaroo_solver.klarner_rivest import (
    DIGIT_KEYS,
    EDEN_BLOCKS,
    TWIG_L_BLOCKS,
    Block,
    WindowModel,
    bit_stream,
    blocks_denominator,
    blocks_diagonal_bound,
    diagonal_growth_bound,
    digit_tower_stream,
    fixed_polyomino_counts,
    kangaroo_bits,
    keyspace_bits,
    learn_layered_model,
    learn_window_model,
    loo_layered_coverage,
    margin_alphabet_cut,
    polyomino_reference_bounds,
    refine_cuts,
    refine_layered_cuts,
    ratio_digits,
    remainder_digit_streams,
    run_corpus_backtest,
    run_remainder_backtest,
    sampling_limited_width,
    saturation_check,
    solved_keys,
    usable_digit_length,
)

SQRT2 = math.sqrt(2.0)
GOLDEN = (1.0 + math.sqrt(5.0)) / 2.0


# --- §3 diagonal machinery -------------------------------------------------


def test_central_binomial_diagonal_bound():
    """F = 1/(1-x-y) has diagonal C(2n,n) ~ 4^n, so the bound must be exactly 4."""
    bound = diagonal_growth_bound({(0, 0): 1, (1, 0): -1, (0, 1): -1})
    assert bound.bound == pytest.approx(4.0, abs=1e-9)
    assert bound.z_star == pytest.approx(0.25, abs=1e-9)


def test_eden_bound_matches_paper():
    assert blocks_diagonal_bound(EDEN_BLOCKS).bound == pytest.approx(6.75, abs=1e-9)


def test_twig_bound_matches_paper():
    assert blocks_diagonal_bound(TWIG_L_BLOCKS).bound == pytest.approx(2 + 2 * SQRT2, abs=1e-9)


def test_reference_bounds_ordered():
    ref = polyomino_reference_bounds()
    assert ref["twigs_L"] < ref["eden"]


def test_blocks_denominator_matches_paper_weights():
    """Σ w = y(1+2x+2x²) for the L twigs, i.e. P = 1 − y − 2xy − 2x²y."""
    assert blocks_denominator(TWIG_L_BLOCKS) == {
        (0, 0): 1,
        (0, 1): -1,
        (1, 1): -2,
        (2, 1): -2,
    }


def test_ceiling_selects_smaller_candidate():
    """The paper discards the spurious C₁₀ root 7.005 using bound monotonicity."""
    blocks = (Block("a", 0, 1, 1), Block("b", 1, 1, 2), Block("c", 2, 1, 2))
    unbounded = blocks_diagonal_bound(blocks)
    lowered = blocks_diagonal_bound(blocks, ceiling=unbounded.bound - 0.5)
    assert lowered.bound <= unbounded.bound
    assert lowered.bound in unbounded.candidates or lowered.bound == unbounded.bound


def test_diagonal_rejects_denominator_without_s():
    with pytest.raises(ValueError):
        diagonal_growth_bound({(0, 0): 1})


def test_polyomino_counts_match_known_values():
    assert fixed_polyomino_counts(8) == [1, 2, 6, 19, 63, 216, 760, 2725]


def test_bound_dominates_enumerated_counts():
    bound = blocks_diagonal_bound(TWIG_L_BLOCKS).bound
    for n, count in enumerate(fixed_polyomino_counts(8), start=1):
        assert count ** (1.0 / n) <= bound


# --- shift-invariant cuts --------------------------------------------------


def test_golden_mean_shift_growth_rate():
    """Forbidding '11' gives per-symbol growth φ = 1.618…"""
    model = WindowModel(width=2, alphabet=(0, 1), windows=frozenset({(0, 0), (0, 1), (1, 0)}))
    assert model.growth_rate() == pytest.approx(GOLDEN, abs=1e-9)


def test_width_one_growth_rate_is_alphabet_size():
    model = learn_window_model([(0, 1, 2, 0, 1)], width=1)
    assert model.growth_rate() == pytest.approx(3.0)


def test_refinement_is_monotone_and_admits_training_streams():
    streams = [(0, 1, 0, 0, 1, 0, 1, 1, 0), (1, 0, 1, 1, 0, 0, 0, 1, 0)]
    ref = refine_cuts(streams, widths=(1, 2, 3, 4))
    assert ref.monotone
    for model in ref.models:
        assert all(model.admits(s) for s in streams)


def test_learned_model_rejects_unseen_window():
    model = learn_window_model([(0, 0, 1, 0, 0)], width=2)
    assert model.admits((0, 0, 1, 0))
    assert not model.admits((1, 1, 0, 0))


# --- layered cuts ----------------------------------------------------------


def test_layered_width_one_count_is_alphabet_product():
    streams = [(0, 1, 2), (1, 2, 2), (2, 0, 1)]
    model = learn_layered_model(streams, width=1)
    # per-position alphabets are {0,1,2}, {0,1,2}, {1,2}
    assert model.admissible_count() == 3 * 3 * 2


def test_layered_counts_non_increasing_and_admit_training():
    streams = [(0, 1, 2, 1), (1, 2, 0, 1), (2, 0, 1, 0), (0, 2, 1, 1)]
    counts = [m.admissible_count() for m in refine_layered_cuts(streams, widths=(1, 2, 3))]
    assert counts == sorted(counts, reverse=True)
    assert counts[-1] >= len(streams)
    for model in refine_layered_cuts(streams, widths=(1, 2, 3)):
        assert all(model.admits(s) for s in streams)


def test_layered_pair_cut_counts_paths_exactly():
    """Two streams over 3 positions: the pair cut admits exactly the chainable tuples."""
    model = learn_layered_model([(0, 0, 0), (1, 1, 1)], width=2)
    assert model.admissible_count() == 2
    assert not model.admits((0, 0, 1))


def test_layered_requires_equal_lengths():
    with pytest.raises(ValueError):
        learn_layered_model([(0, 1), (0, 1, 2)], width=1)


def test_margin_cut_widens_alphabet_and_admits_more():
    streams = [(0, 1), (2, 0)]
    tight = margin_alphabet_cut(streams, 0)
    wide = margin_alphabet_cut(streams, 2)
    assert tight.admissible_count() < wide.admissible_count()
    assert not tight.admits((3, 0))
    assert wide.admits((3, 0))


def test_loo_coverage_never_exceeds_corpus():
    streams = [(0, 1, 1), (1, 0, 1), (1, 1, 0)]
    loo = loo_layered_coverage(streams, width=1)
    assert loo.tested == 3
    assert 0 <= loo.admitted <= 3


# --- C-Theory application --------------------------------------------------


def test_digit_tower_stream_length_and_alphabet():
    keys = solved_keys(min_n=60)
    assert keys
    for _, k in keys[:5]:
        stream = digit_tower_stream(k)
        assert len(stream) == len(DIGIT_KEYS)
        assert all(v >= 0 for v in stream)


def test_bit_stream_round_trip():
    assert bit_stream(0b1011, 6) == (0, 0, 1, 0, 1, 1)


def test_keyspace_and_kangaroo_bits():
    assert keyspace_bits(134, 2.0) == pytest.approx(134.0)
    assert keyspace_bits(8, 7.0) == pytest.approx(8 * math.log2(7))
    assert kangaroo_bits(134.0) == pytest.approx(67.0 + math.log2(2.08))


def test_corpus_backtest_shape_and_soundness():
    data = run_corpus_backtest(tower_widths=(1, 2), margins=(0, 3), bit_widths=(1, 2))
    assert data["keys_tested"] >= 80
    assert data["reference_bounds"]["eden"] == pytest.approx(6.75, abs=1e-9)
    assert data["reference_check"]["twig_bound_dominates"] is True

    cuts = data["coefficient_tower"]["cuts"]
    counts = [c["admissible_count"] for c in cuts]
    assert counts == sorted(counts, reverse=True)

    # The corpus fills every bit window, so the bit-level cut gives no reduction.
    assert data["key_bits"]["refinement"]["bounds"][-1] == pytest.approx(2.0, abs=1e-9)
    assert data["projections"][0]["bits_saved"] == pytest.approx(0.0, abs=1e-6)

    margin = data["coefficient_tower"]["margin_sound"]
    if margin["margin"] is not None:
        loo = {row["margin"]: row["loo_coverage_pct"] for row in
               data["coefficient_tower"]["margin_cuts"]}
        assert loo[margin["margin"]] == 100.0


# --- remainder coordinates + sample-size diagnostics -----------------------


def test_ratio_digits_normalises_to_the_unit_interval():
    # 3/8 = 0.011₂, and the same ratio in a different modulus gives the same digits.
    assert ratio_digits(3, 8, 2, 3) == (0, 1, 1)
    assert ratio_digits(300, 800, 2, 3) == (0, 1, 1)
    assert ratio_digits(0, 8, 2, 4) == (0, 0, 0, 0)
    # A remainder saturating its interval must not overflow the digit window.
    assert ratio_digits(7, 8, 2, 3) == (1, 1, 1)
    assert ratio_digits(8, 8, 2, 3) == (1, 1, 1)
    assert ratio_digits(5, 10, 10, 2) == (5, 0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"value": 1, "modulus": 4, "base": 1, "length": 2},
        {"value": 1, "modulus": 4, "base": 2, "length": 0},
        {"value": 1, "modulus": 0, "base": 2, "length": 2},
    ],
)
def test_ratio_digits_rejects_degenerate_arguments(kwargs):
    with pytest.raises(ValueError):
        ratio_digits(**kwargs)


def test_remainder_streams_drop_keys_without_the_resolution():
    """A modulus below base^length cannot carry the digits, so those keys are excluded."""
    coarse = remainder_digit_streams(level="delta3", base=2, length=2)
    fine = remainder_digit_streams(level="delta3", base=2, length=40)
    assert coarse
    assert all(len(s) == 2 for s in coarse)
    # δ₃ lives modulo S₃², which is far too small for 40 binary digits at any tier.
    assert len(fine) < len(coarse)


def test_remainder_streams_reject_unknown_level():
    with pytest.raises(ValueError):
        remainder_digit_streams(level="delta9")


def test_usable_digit_length_shrinks_as_more_keys_are_demanded():
    lengths = [usable_digit_length(level="D1", min_keys=mk) for mk in (30, 50, 70)]
    assert lengths == sorted(lengths, reverse=True)
    assert len(remainder_digit_streams(level="D1", length=lengths[0])) >= 30


def test_saturation_check_matches_the_coupon_collector_expectation():
    streams = [(0, 1, 0, 1, 1, 0), (1, 1, 0, 0, 1, 0)]
    sat = saturation_check(streams, 2)
    assert sat.alphabet == 2
    assert sat.capacity == 4
    assert sat.samples == 10
    assert sat.distinct == 4
    assert sat.expected_distinct == pytest.approx(4.0 * (1.0 - math.exp(-2.5)), abs=1e-9)
    # 10 samples cannot reliably fill 4 windows, so this width proves nothing.
    assert sat.sampling_limited is True
    assert sat.structure_evidence is False


def test_saturation_flags_structure_only_outside_the_sampling_limited_regime():
    # Golden-mean streams never contain '11', with plenty of samples to have shown it.
    forbidden = [(0, 1, 0, 0, 1, 0, 1, 0, 0, 0) for _ in range(100)]
    sat = saturation_check(forbidden, 2)
    assert sat.sampling_limited is False
    assert sat.distinct == 3
    assert sat.structure_ratio < 0.95
    assert sat.structure_evidence is True

    # The same sample size over unrestricted windows is not evidence of anything.
    unbiased = saturation_check([(0, 0, 0, 1, 1, 0, 1, 1) for _ in range(100)], 2)
    assert unbiased.structure_evidence is False
    assert unbiased.structure_ratio == pytest.approx(1.0, abs=1e-6)


def test_sampling_limited_width_is_the_first_unsaturable_width():
    streams = [bit_stream(k, n) for n, k in solved_keys(1)]
    ceiling = sampling_limited_width(streams)
    assert ceiling > 1
    assert saturation_check(streams, ceiling).sampling_limited is True
    assert saturation_check(streams, ceiling - 1).sampling_limited is False


def test_remainder_backtest_claims_no_structure_it_cannot_defend():
    data = run_remainder_backtest(widths=(1, 2, 3, 8), levels=("D1", "delta2", "delta4"))
    assert data["key_bits_ceiling"]["sampling_limited_width"] > 6

    levels = {lv["level"]: lv for lv in data["levels"]}
    assert set(levels) == {"D1", "delta2", "delta4"}
    # δ₄'s anchor square carries no usable digits at these tiers.
    assert "skipped" in levels["delta4"]

    d1 = levels["D1"]
    assert d1["keys"] >= 30
    bounds = d1["refinement"]["bounds"]
    assert bounds == sorted(bounds, reverse=True)
    assert bounds[0] == pytest.approx(2.0, abs=1e-9)

    for level in (d1, levels["delta2"]):
        for sat, loo in zip(level["saturation"], level["loo"]):
            # A cut is only usable when the corpus could have refuted it *and* held-out
            # keys survive it; the narrow high-width cuts fail both.
            if sat["width"] >= level["sampling_limited_width"]:
                assert not sat["structure_evidence"]
            elif loo["coverage_pct"] == 100.0:
                assert sat["structure_ratio"] == pytest.approx(1.0, abs=0.05)
