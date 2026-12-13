"""Tests for O'Reilly methods registry and corpus backtest."""

from __future__ import annotations

import pytest

from kangaroo_solver.ctheory import decompose_level1
from kangaroo_solver.oreilly_methods import (
    ALL_METHOD_IDS,
    METHOD_REGISTRY,
    backtest_glv_decomposition,
    backtest_glv_endomorphism,
    backtest_method_on_key,
    backtest_pollard_sqrt_bound,
    backtest_pubkey_verify,
    backtest_secp256k1_curve,
    index_calculus_applicability,
    list_methods,
    mov_embedding_degree_estimate,
    pollard_sqrt_bound_metrics,
    run_corpus_backtest,
    secp256k1_on_curve,
    verify_glv_corpus,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import G, scalar_mul


def test_registry_complete():
    assert set(METHOD_REGISTRY) == set(ALL_METHOD_IDS)
    assert len(list_methods()) == len(ALL_METHOD_IDS)


def test_pollard_sqrt_bound_formula():
    m = pollard_sqrt_bound_metrics(1_000_000)
    assert m["within_10pct"] is True
    assert m["expected_ops_2_08_sqrt"] > 0


def test_mov_not_applicable():
    m = mov_embedding_degree_estimate()
    assert m["applicable_to_break_ecdlp"] is False
    assert m["phi_g_equals_lambda_g"] is True


def test_index_calculus_not_applicable():
    m = index_calculus_applicability()
    assert m["applicable_to_secp256k1_ecdlp"] is False


def test_glv_corpus_verify():
    assert verify_glv_corpus() is True


def test_secp256k1_generator_on_curve():
    x, y = G
    assert secp256k1_on_curve(x, y)


def test_pubkey_verify_p105():
    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_pubkey_verify(105, k)
    assert r.success is True


def test_glv_decomposition_p130():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_glv_decomposition(130, k)
    assert r.success is True
    assert r.metrics["half_width"] <= 129


def test_glv_endomorphism():
    p = get_puzzle(120)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_glv_endomorphism(120, k)
    assert r.success is True


def test_csp_propagation_p105():
    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_method_on_key("csp_propagation", 105, k, run_kangaroo=False)
    assert r.success is True


def test_corpus_backtest_all_keys_fast():
    data = run_corpus_backtest(min_n=130, run_kangaroo=False)
    assert data["keys_tested"] >= 1
    assert data["summary"]["pubkey_verify"]["success_count"] == data["keys_tested"]
    assert data["summary"]["glv_decomposition"]["success_count"] == data["keys_tested"]
    assert data["mov_falsification"]["applicable_to_break_ecdlp"] is False


def test_programming_bitcoin_ec_roundtrip():
    p = get_puzzle(75)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_method_on_key("programming_bitcoin_ec", 75, k)
    assert r.success is True


def test_pollard_sqrt_all_solved():
    fails = 0
    for p in load_puzzles():
        if not p.private_key:
            continue
        k = int(p.private_key, 16)
        r = backtest_pollard_sqrt_bound(p.number, k)
        if not r.success:
            fails += 1
    assert fails == 0


def test_ctheory_d1_interval_high_n():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_method_on_key("ctheory_d1_interval", 130, k)
    assert r.applicable
    assert r.success is True


@pytest.mark.slow
def test_kangaroo_smoke_synthetic():
    """Live Pollard on width ≤ 2^14 — mark slow; skip in default pytest."""
    from kangaroo_solver.kangaroo import pollard_kangaroo
    from kangaroo_solver.secp256k1 import compress_pubkey

    k = 50_000
    pub = compress_pubkey(scalar_mul(k))
    lo, hi = k - 32, k + 32
    res = pollard_kangaroo(pub, lo, hi, max_wild_steps=2_000_000, seed=7)
    assert res is not None
    assert res.private_key == k
