"""Tests for affine ECDSA nonce recovery (arXiv:2504.13737)."""

from __future__ import annotations

import pytest

from kangaroo_solver.arxiv_methods import (
    ALL_METHOD_IDS,
    METHOD_REGISTRY,
    backtest_method,
    run_synthetic_backtest,
)
from kangaroo_solver.ecdsa_affine_nonce import (
    ECDSASignature,
    brute_affine_coefficients,
    message_hash,
    recover_private_key_affine,
    recover_private_key_nonce_reuse,
    sign_affine_pair,
    sign_with_nonce,
    synthetic_roundtrip,
)
from kangaroo_solver.secp256k1 import N, compress_pubkey, scalar_mul, verify_private_key


def test_paper_equation_15_recovery():
    """Matches paper appendix recover_key.py."""
    priv = 0xDEADBEEF
    a, b = 2, 7
    k1 = 34346754854893457289357283057230582930523052375835723057 % N
    msg = b"Affinely related nonces are insecure"
    sig1, sig2, _ = sign_affine_pair(priv, k1, a=a, b=b, message1=msg, message2=msg)
    recovered = recover_private_key_affine(sig1, sig2, a=a, b=b)
    assert recovered == priv % N


def test_same_message_affine_nonces():
    priv = 99_001
    k1 = 1_000_003
    row = synthetic_roundtrip(priv, a=1, b=1, k1=k1, same_message=True)
    assert row["success"] is True


def test_counter_nonce_a1_b1():
    priv = 0x123456789ABCDEF0
    row = synthetic_roundtrip(priv, a=1, b=1, k1=900_000_007, same_message=False)
    assert row["success"] is True


def test_nonce_reuse_different_messages():
    priv = 0xF00D
    k = 123_456_789
    sig1 = sign_with_nonce(priv, message_hash(b"one"), k)
    sig2 = sign_with_nonce(priv, message_hash(b"two"), k)
    assert sig1.r == sig2.r
    d, recovered_k = recover_private_key_nonce_reuse(sig1, sig2)
    assert d == priv % N
    assert recovered_k == k % N


def test_bruteforce_finds_true_relation():
    priv = 0x13579BDF
    a_true, b_true = 3, -2
    k1 = 55_555
    sig1, sig2, _ = sign_affine_pair(
        priv, k1, a=a_true, b=b_true,
        message1=b"x", message2=b"y",
    )
    pub = compress_pubkey(scalar_mul(priv))
    hits = brute_affine_coefficients(sig1, sig2, pub, a_range=range(-5, 6), b_range=range(-5, 6))
    assert any(h["a"] == a_true and h["b"] == b_true for h in hits)


def test_verify_recovered_against_pubkey():
    priv = 2**67 + 12345
    row = synthetic_roundtrip(priv, a=5, b=11, k1=2**40 + 7, same_message=False)
    assert verify_private_key(int(row["recovered"]), str(row["pubkey"]))


def test_degenerate_denominator_returns_none():
    """Identical signatures → zero denominator."""
    sig = ECDSASignature(z=1, r=2, s=3)
    assert recover_private_key_affine(sig, sig, a=1, b=0) is None


@pytest.mark.parametrize("method_id", ALL_METHOD_IDS)
def test_arxiv_method_backtest(method_id):
    r = backtest_method(method_id)
    if r.applicable:
        assert r.success is True
    else:
        assert r.success is False


def test_registry_complete():
    assert set(METHOD_REGISTRY) == set(ALL_METHOD_IDS)


def test_synthetic_backtest_bundle():
    data = run_synthetic_backtest()
    assert data["success_count"] >= 4
    assert data["results"]
