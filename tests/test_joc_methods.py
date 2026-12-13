"""Tests for JoC methods registry and corpus backtest."""

from __future__ import annotations

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.d1_narrowing import narrowed_d1_interval
from kangaroo_solver.joc_methods import (
    ALL_METHOD_IDS,
    METHOD_REGISTRY,
    applicability_secp256k1,
    backtest_csp_slot,
    backtest_interval_dlog,
    backtest_method_on_key,
    ddl_error_probability,
    ddl_interval_dlog_feasible,
    ec_hnp_bits_to_tractable,
    evaluate_hunt_slot,
    hnp_interval_from_msb_leak,
    list_methods,
    run_corpus_backtest,
    verify_known_key_roundtrip,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles


def test_registry_complete():
    assert set(METHOD_REGISTRY) == set(ALL_METHOD_IDS)
    assert len(list_methods()) == len(ALL_METHOD_IDS)


def test_cover_attack_not_applicable():
    app = applicability_secp256k1("cover_attack")
    assert app["applicable"] is False
    assert "F_p" in app["reason"] or "prime" in app["reason"].lower()


def test_ddl_error_decreases_with_time():
    assert ddl_error_probability(1000, 100) > ddl_error_probability(1000, 1000)


def test_hnp_interval_contains_key():
    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    lo, hi = hnp_interval_from_msb_leak(k, 105, leaked_msb=50)
    assert lo <= k <= hi


def test_interval_dlog_known_key_p105():
    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_interval_dlog(105, k)
    assert r.applicable
    assert r.success is True
    assert r.metrics["d1_in_interval"] is True
    assert r.metrics["narrow_d1_ops"] < r.metrics["full_d1_ops"]


def test_csp_slot_p105():
    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_csp_slot(105, k, r2_pct=0.05)
    assert r.success is True


def test_verify_roundtrip_corpus():
    for p in load_puzzles():
        if not p.private_key or p.number < 105:
            continue
        k = int(p.private_key, 16)
        assert verify_known_key_roundtrip(p.number, k)


def test_corpus_backtest_runs():
    data = run_corpus_backtest(min_n=130, methods=("interval_dlog", "csp_slot"), include_reencoding_audit=False)
    assert data["keys_tested"] >= 1
    assert "interval_dlog" in data["summary"]
    assert data["summary"]["interval_dlog"]["success_count"] >= 1


def test_evaluate_hunt_slot_p130_true_coords():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, "high_n_minmax")
    ev = evaluate_hunt_slot(
        130,
        r2=r2,
        c2=c2,
        delta2=delta2,
        c1=c1,
        d1_lo=iv.d1_lo,
        d1_hi=iv.d1_hi,
        r2_pct=0.05,
    )
    assert ev.csp_reachable
    assert ev.d1_ops_estimate < ev.full_puzzle_ops
    assert iv.d1_lo <= d1 <= iv.d1_hi


def test_ec_hnp_synthetic_reports_bits():
    p = get_puzzle(120)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_method_on_key("ec_hnp_synthetic", 120, k)
    assert r.applicable is False
    assert r.metrics.get("msb_bits_needed") is not None


def test_ddl_not_applicable_pubkey_only():
    p = get_puzzle(110)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r = backtest_method_on_key("ddl_bounds", 110, k)
    assert r.applicable is False


def test_ddl_interval_model():
    m = ddl_interval_dlog_feasible(2**40, time_budget=2**20)
    assert m["beats_sqrt_at_target_error"] is False
