"""Tests for the secp256k1 ECDSA discrete-log simulation."""

from __future__ import annotations

import pytest

from shor_sim.ecdsa import (
    ECDSA_CANDIDATES,
    MethodProfile,
    generate_keypair,
    self_improving_ecdsa,
    simulate_trial,
    verify_private_key,
    _scalar_mul,
    _point_decompress,
)


def test_secp256k1_math_roundtrip() -> None:
    d, pub = generate_keypair(20, rng=7)
    q = _point_decompress(pub)
    assert _scalar_mul(d, q) is not None
    assert verify_private_key(d, pub)


def test_simulate_trial_respects_max_bits() -> None:
    d, pub = generate_keypair(20, rng=5)
    profile = MethodProfile("tiny", max_bits=10, base_p=1.0)
    success, _, _ = simulate_trial(pub, d, "tiny", 20, rng=5, profiles={"tiny": profile})
    assert not success


def test_self_improving_ecdsa_basic() -> None:
    history, params = self_improving_ecdsa(
        initial_bit_length=20,
        max_bit=40,
        max_gens=5,
        empirical_passes=3,
        seed=11,
        verbose=False,
    )
    assert len(history) == 5
    assert params.trials >= 1
    assert all(r.bit_length <= 40 for r in history)


def test_self_improving_ecdsa_tune_methods() -> None:
    history, params = self_improving_ecdsa(
        initial_bit_length=20,
        max_bit=50,
        max_gens=8,
        empirical_passes=3,
        seed=13,
        tune_methods=True,
        candidate_methods=("bsgs", "kangaroo", "hybrid"),
        method_policy="ucb",
        verbose=False,
    )
    assert params.method in ECDSA_CANDIDATES
    assert len(history) <= 8


def test_self_improving_ecdsa_unknown_method() -> None:
    with pytest.raises(ValueError, match="unknown ECDSA method"):
        self_improving_ecdsa(initial_bit_length=10, max_gens=1, method="notamethod", seed=1)
