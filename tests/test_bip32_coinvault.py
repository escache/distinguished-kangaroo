"""Tests for BIP32 / CoinVault derivation and puzzle-mask oracle."""

from __future__ import annotations

from analyze_creator_generator import FitResult, gen_bip32_mask, load_puzzles
from kangaroo_solver.bip32 import (
    PATH_TEMPLATES,
    ckd_priv,
    derive_path,
    master_from_seed,
    masked_key_at,
    puzzle_mask,
)


def test_bip32_test_vector_1_master():
    """BIP-0032 test vector 1 — master key from seed."""
    seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    m = master_from_seed(seed)
    assert m.key == int(
        "e8f32e723decf4051aefac8e2c93c9c5b214313817cdb01a1494b917c8436b35", 16
    )
    assert m.chain_code.hex() == (
        "873dff81c02f525623fd1fe5167eac3a55a049de3d314bb42ee227ffed37d508"
    )


def test_bip32_test_vector_1_hardened_and_normal():
    seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    m = master_from_seed(seed)

    m0h = derive_path(m, "m/0'")
    assert m0h.key == int(
        "edb2e14f9ee77d26dd93b4ecede8d16ed408ce149b6cd80b0715a2d911a0afea", 16
    )
    assert m0h.chain_code.hex() == (
        "47fdacbd0f1097043b78c63c20c34ef4ed9a111d980047ad16282c7ae6236141"
    )

    m0h1 = derive_path(m, "m/0'/1")
    assert m0h1.key == int(
        "3c6cb8d0f6a264c91ea8b5030fadaa8e538b020f0a387421a12de9319dc93368", 16
    )

    m0h12h = derive_path(m, "m/0'/1/2'")
    assert m0h12h.key == int(
        "cbce0d719ecf7431d88e6a89fa1483e02e35092af60c042b1df2ff59fa424dca", 16
    )


def test_puzzle_mask_formula():
    assert puzzle_mask(0xFFFFFFFF, 8) == 0x80 + (0xFFFFFFFF & 0x7F)
    assert puzzle_mask(0x15, 5) == 0x10 + (0x15 & 0x0F)
    # Already-masked key is a fixed point of the mask for that n.
    assert puzzle_mask(0x15, 5) == 0x15


def test_coinvault_signing_key_is_m_i():
    """CoinVault getPrivateSigningKey(i) ≡ BIP32 m/i."""
    seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    m = master_from_seed(seed)
    k3 = ckd_priv(m, 3).key
    assert derive_path(m, "m/3").key == k3
    assert masked_key_at(m, "m/{n}", 3) == puzzle_mask(k3, 3)


def test_roundtrip_synthetic_wallet_perfect_fit():
    """If we *are* the creator with a known BIP32 seed, the oracle reports PERFECT."""
    seed = b"coinvault-oracle-self-test-seed"
    master = master_from_seed(seed)
    puzzles = load_puzzles()
    synthetic = []
    for p in puzzles:
        if p.bits > 40 or not p.solved:
            continue
        k = masked_key_at(master, "m/{n}", p.bits)
        synthetic.append(
            type(p)(
                bits=p.bits,
                range_min=p.range_min,
                range_max=p.range_max,
                address=p.address,
                hash160=p.hash160,
                public_key=p.public_key,
                private_key=k,
            )
        )
    results = gen_bip32_mask(
        synthetic,
        [seed],
        path_templates=(("coinvault_m/n", "m/{n}"),),
    )
    assert results
    best = results[0]
    assert isinstance(best, FitResult)
    assert best.perfect, (best.name, best.matched, best.mismatched)


def test_real_puzzle_keys_no_default_seed_fit():
    """Default seeds must not accidentally Perfect-Fit the real keys."""
    puzzles = load_puzzles()
    results = gen_bip32_mask(
        puzzles,
        [b"bitcoin", b"puzzle", 0, 1, b"\x00" * 32],
        path_templates=PATH_TEMPLATES[:3],
    )
    assert results
    assert not any(r.perfect for r in results)
    assert all(len(r.params["significant_matched"]) == 0 for r in results)
