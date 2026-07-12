"""Feasibility report for address-only puzzle #131."""

from __future__ import annotations

from analyze_ctheory_puzzle131 import build_report


def test_puzzle131_not_solvable_with_current_data():
    data = build_report()
    assert data["puzzle"] == 131
    assert data["has_pubkey"] is False
    assert data["verdict"]["can_solve_with_current_data"] is False
    assert data["trailing_in_range"] is False


def test_sigma_predictions_present():
    data = build_report()
    s = data["sigma_n"]
    assert s["fused_r2"] > 20_000
    assert s["lattice_count"] > 1000
    assert s["gap5_extrap"] is not None
