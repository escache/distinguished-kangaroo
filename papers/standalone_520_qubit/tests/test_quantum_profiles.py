"""Tests for the quantum resource model's profile-comparison framework."""

import pytest

from shor_sim.quantum import (
    PROFILES,
    code_distance,
    code_distance_total_failure,
    compare_profiles,
    estimate_profile,
    estimate_quantum_resources,
)


def test_depth_limited_is_cycle_limited():
    # The depth-limited regime is cycle-limited: 524,288 layers x 1us
    # = ~0.524 s (+ one-time 137.5-cycle pipeline fill). It must NOT be
    # depth x 5.5d x 1us (~72 s / 1.2 min) — that double-counts
    # distillation.
    e = estimate_quantum_resources(256)
    sc = e.platforms["superconducting"]
    assert 0.524 < sc.time_depth_s < 0.53


def test_sequential_regime_unchanged():
    e = estimate_quantum_resources(256)
    # 16,842,752 gates x 137.5 cycles x 1us ~ 2315.9 s ~ 38.6 min.
    assert e.platforms["superconducting"].time_sequential_s == (
        e.total_gates * e.toffoli_cycles * 1e-6
    )
    assert 2300.0 < e.platforms["superconducting"].time_sequential_s < 2330.0


def test_total_failure_distance_smaller_or_equal():
    e_pg = estimate_quantum_resources(256, distance_mode="per_gate")
    e_tf = estimate_quantum_resources(256, distance_mode="total_failure")
    assert e_tf.code_distance <= e_pg.code_distance
    assert e_tf.code_distance % 2 == 1
    assert e_tf.code_distance >= 3


def test_unknown_distance_mode():
    with pytest.raises(ValueError):
        estimate_quantum_resources(256, distance_mode="bogus")


def test_code_distance_total_failure_applies_budget_over_volume():
    assert code_distance_total_failure(1e-3, 1e-3, 1000) == code_distance(
        1e-3, 1e-6
    )


def test_ecdlp_textbook_register_counting():
    est = estimate_profile(PROFILES["ecdlp_textbook"], 256)
    assert est.logical_qubits == 7 * 256
    assert est.toffoli_gates is None  # no gate model: register accounting only
    assert est.time_note == "no gate model (register accounting only)"


def test_luo_2026_anchor():
    est = estimate_profile(PROFILES["luo_2026"], 256)
    assert est.logical_qubits == 835
    assert est.toffoli_gates == pytest.approx(1056.0 * 256**3 / 8.0, rel=1e-9)
    assert est.profile.complete_circuit
    assert est.physical_qubits is None  # not published for this profile


def test_luo_2026_formula_extrapolates():
    est = estimate_profile(PROFILES["luo_2026"], 512)
    # 3n + 6 floor(log2 n) + 19
    assert est.logical_qubits == 3 * 512 + 6 * 9 + 19
    assert est.toffoli_gates == pytest.approx(1056.0 * 512**3 / 9.0, rel=1e-9)


def test_babbush_2026_anchors():
    lowq = estimate_profile(PROFILES["babbush_2026_lowq"], 256)
    lowg = estimate_profile(PROFILES["babbush_2026_lowg"], 256)
    assert lowq.logical_qubits == 1200
    assert lowq.toffoli_gates == 90_000_000.0
    assert lowq.physical_qubits == 500_000
    assert lowg.logical_qubits == 1450
    assert lowg.toffoli_gates == 70_000_000.0
    # 256-bit anchor only:
    assert estimate_profile(PROFILES["babbush_2026_lowq"], 128).logical_qubits is None


def test_chevignard_2026_anchor():
    est = estimate_profile(PROFILES["chevignard_2026"], 256)
    assert est.logical_qubits == 1098
    assert est.toffoli_gates is None


def test_compare_profiles_default_covers_all_registered():
    rows = compare_profiles(256)
    assert [r.profile.name for r in rows] == list(PROFILES)
    assert all(r.bit_length == 256 for r in rows)


def test_compare_profiles_unknown_name():
    with pytest.raises(ValueError):
        compare_profiles(256, names=["nope"])
