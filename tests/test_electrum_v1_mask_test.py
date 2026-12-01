from research.puzzles.electrum_v1_mask_test import (
    child_key,
    master_public_key,
    seed_variants,
    sha256d,
    stretch_key,
)


def test_sha256d_is_double_sha256():
    import hashlib

    expected = hashlib.sha256(hashlib.sha256(b"electrum").digest()).digest()
    assert sha256d(b"electrum") == expected


def test_child_formula_matches_direct_construction():
    master = stretch_key("000102030405060708090a0b0c0d0e0f", rounds=10)
    mpk = master_public_key(master)
    sequence = int.from_bytes(sha256d(b"7:0:" + mpk), "big")
    from kangaroo_solver.secp256k1 import N

    assert child_key(master, mpk, 0, 7) == (master + sequence) % N


def test_seed_variants_are_unique_and_even_hex():
    variants = seed_variants("bitcoin")
    values = [value for _, value in variants]
    assert len(values) == len(set(values))
    assert all(len(value) % 2 == 0 for value in values)
    assert all(bytes.fromhex(value) is not None for value in values)
