"""Tests for Prior-Weighted Stratified Kangaroo (PWSK)."""

from __future__ import annotations

import math

from kangaroo_solver.pwsk import (
    histogram_prior,
    prior_from_solved_puzzles,
    pwsk_solve,
    theoretical_speedup,
    uniform_prior,
)
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul


def test_uniform_prior_speedup_is_one():
    p = uniform_prior(16)
    assert abs(theoretical_speedup(p) - 1.0) < 1e-9
    assert abs(p.entropy_bits() - 4.0) < 1e-9


def test_peaked_prior_speedup_gt_one():
    # All mass in first bin after smoothing still peaked.
    p = histogram_prior([0.01] * 50, n_strata=8, pseudocount=0.05)
    assert theoretical_speedup(p) > 1.5
    assert p.entropy_bits() < math.log2(8) - 0.5


def test_pwsk_recovers_synthetic_key():
    bits = 12
    lo, hi = 1 << (bits - 1), (1 << bits) - 1
    k = lo + 100
    pub = compress_pubkey(scalar_mul(k))
    assert pub is not None
    result = pwsk_solve(
        pub, lo, hi,
        prior=uniform_prior(1),
        n_strata=1,
        total_budget=300_000,
        tame_per_stratum=8,
        seed=7,
    )
    assert result is not None
    assert result.private_key == k


def test_empirical_prior_loads():
    p = prior_from_solved_puzzles(8, max_bits=70)
    assert p.n_strata == 8
    assert abs(sum(p.masses) - 1.0) < 1e-9
    # Solved keys look near-uniform → speedup should stay modest.
    assert 1.0 <= theoretical_speedup(p) < 3.0
