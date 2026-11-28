"""Tests for the puzzle #71 prediction audit (falsification of the 2^31 claim)."""

from __future__ import annotations

import math

import research.ctheory.audit_puzzle71_prediction as audit
from kangaroo_solver.ctheory import decompose_full


def test_claimed_central_key_decomposes_to_transcript_values():
    d = decompose_full(audit.CLAIMED_K)
    assert (d.r2, d.c2, d.delta2) == (230, 1, 24968)
    assert (d.r1, d.c1, d.d1) == (12244868, 0, 48879394302000)
    assert audit.LO <= audit.CLAIMED_K <= audit.HI


def test_exact_r2_leaves_a_2_66_space_not_2_31():
    keys = audit.keys_with_r2(230)
    assert math.log2(keys) > 65.0
    # The circulated "R1 x R2 = 2.8e9 candidates" understates this by >2^30.
    assert keys > audit.CLAIMED_CANDIDATES * 2**30


def test_r2_partition_sums_to_the_full_range():
    """Every key in the range belongs to exactly one R2 class: no reduction."""
    lo, hi = 1 << 12, (1 << 13) - 1
    seen = {decompose_full(k).r2 for k in range(lo, hi + 1)}
    assert sum(audit.keys_with_r2(r2, lo, hi) for r2 in seen) == hi - lo + 1


def test_remainder_ratios_are_uniform_like():
    rows = audit.solved_rows()
    assert len(rows) >= 15
    for ratios in ([r.d1_ratio for r in rows], [r.d2_ratio for r in rows]):
        assert 0.3 < sum(ratios) / len(ratios) < 0.7
        assert min(ratios) < 0.15 and max(ratios) > 0.85


def test_central_key_recipe_misses_by_a_huge_margin_even_with_oracle_r2():
    for r in audit.solved_rows():
        pred = audit.predicted_central_key(r.n, r2=r.r2)
        assert abs(pred - r.k) > 2**40
