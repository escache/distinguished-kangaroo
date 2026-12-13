from research.puzzles.fullwidth_constraint_test import (
    KnownKey,
    gf2_add,
    lcg_seed_constraint,
    matching_low_bits,
    xorshift_seed_constraints,
)
from research.puzzles.entropy_prefix_test import _xorshift256


def test_matching_low_bits():
    assert matching_low_bits(0b101000, 0b001000, 6) == 5
    assert matching_low_bits(0b101011, 0b101000, 6) == 0
    assert matching_low_bits(7, 7, 3) == 3


def test_gf2_solver_detects_contradiction():
    pivots = {}
    assert gf2_add((1 << 3) << 1 | 0, pivots)
    assert not gf2_add((1 << 3) << 1 | 1, pivots)


def test_lcg_constraints_recover_consistent_seed_residue():
    multiplier, increment, seed = 5, 3, 0x1234
    state = seed
    keys = []
    for index in range(1, 14):
        state = (multiplier * state + increment) & ((1 << 256) - 1)
        width = index - 1
        keys.append(KnownKey(index, (1 << width) | (state & ((1 << width) - 1))))
    result = lcg_seed_constraint(keys, multiplier, increment, "test")
    assert result["consistent"]
    assert int(result["seed_residue_hex"], 16) == seed % (1 << 12)


def test_symbolic_xorshift_accepts_a_generated_sequence():
    stream = _xorshift256(0xBEEF, 16)
    keys = [KnownKey(index, next(stream)) for index in range(1, 24)]
    result = xorshift_seed_constraints(keys)
    assert result["consistent"]
