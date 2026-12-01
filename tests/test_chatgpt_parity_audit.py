from research.puzzles.audit_chatgpt_parity import (
    binomial_upper,
    candidate_predictions,
    mixed_digits,
)


def test_mixed_radix_digits_reconstruct_mod_210():
    value = 0x349B84B6431A6C4EF1
    d0, d1, d2, d3 = mixed_digits(value)
    assert (d0, d1, d2, d3) == (1, 1, 3, 4)
    assert (d0 + 2 * d1 + 6 * d2 + 30 * d3) % 210 == value % 210


def test_named_rule_is_in_a_disjoint_finite_family():
    candidates = candidate_predictions([1, 3, 7])
    names = [name for name, _ in candidates]
    assert len(names) == 2 * (2 + 3 + 5 + 7)
    assert len(names) == len(set(names))
    assert "d2==0:odd" in names


def test_binomial_upper_small_case():
    assert binomial_upper(3, 3) == 1 / 8
    assert binomial_upper(3, 2) == 1 / 2


def test_gap5_tail_is_exploratory_not_part_of_candidate_family():
    # The candidate family remains strictly the original one-step digit splits.
    candidates = candidate_predictions([1, 3, 7])
    assert all("gap" not in name for name, _ in candidates)
