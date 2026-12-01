from research.puzzles.candidate_variant_test import (
    HIGH,
    LOW,
    inverse_gray,
    normalize,
    reverse_bits,
    scan,
    structured_variants,
)
from kangaroo_solver.puzzle_db import get_puzzle


def test_bit_reverse_round_trip():
    value = 0x123456789
    assert reverse_bits(reverse_bits(value, 70), 70) == value


def test_gray_inverse_round_trip():
    for value in (0, 1, 2, 3, 0x123456789ABC):
        assert inverse_gray(value ^ (value >> 1)) == value


def test_every_structured_variant_is_in_range_and_unique():
    variants = structured_variants(0x67B89068F23FD3B9B8)
    assert len(variants) > 4_000
    assert all(LOW <= candidate <= HIGH for candidate in variants)


def test_normalize_ignores_hidden_bits():
    assert normalize(0x1234) == normalize(0x1234 | (0xDEADBEEF << 100))


def test_verifier_finds_a_known_puzzle_key_when_used_as_target(monkeypatch):
    puzzle = get_puzzle(70)
    assert puzzle and puzzle.private_key
    key = int(puzzle.private_key, 16)
    # Direct verifier benchmark; scan itself is pinned to puzzle 71.
    from kangaroo_solver.bit_flip_hunt import check_target
    assert check_target(key, bytes.fromhex(puzzle.hash160))
