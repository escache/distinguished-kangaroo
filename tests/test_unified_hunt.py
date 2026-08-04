"""Tests for contract-driven unified hunt (Tier discipline, slot contract, PWSK, ladder)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from kangaroo_solver.miss_ladder import LADDER, plan_miss_ladder
from kangaroo_solver.pwsk_budget import (
    allocate_slot_budgets,
    annotate_manifest_budgets,
    fused_distance_prior,
)
from kangaroo_solver.slot_contract import (
    SLOT_CONTRACT_VERSION,
    attach_contract_metadata,
    contract_banner,
    seal_manifest_for_gpu,
)
from kangaroo_solver.tier_discipline import (
    TIER_III_FORBIDDEN,
    is_forbidden_method,
    validate_manifest,
    validate_plan_methods,
)

ROOT = Path(__file__).resolve().parents[1]


def test_tier_iii_deny_list_covers_falsified_methods():
    for name in (
        "wrapped_ct",
        "trailing_as_key",
        "blind_ratio",
        "glv_d1",
        "puzzle_bounded",
        "orbit_score",
        "low71_as_key",
    ):
        assert is_forbidden_method(name), name
    assert is_forbidden_method("d1_kangaroo") is None
    assert is_forbidden_method("high_n_minmax") is None
    assert "wrapped_ct" in TIER_III_FORBIDDEN


def test_validate_plan_methods_blocks_tier_iii():
    ok = validate_plan_methods(["d1_kangaroo", "pwsk", "two_phase_high_n"])
    assert ok.ok
    bad = validate_plan_methods(["wrapped_ct", "trailing_as_key"])
    assert not bad.ok
    assert any(f.code == "tier_iii_blocked" for f in bad.findings)


def test_glv_blocked_on_135_hotpath():
    report = validate_plan_methods(["glv"], target="135")
    assert not report.ok
    assert any(f.code == "glv_off_hotpath" for f in report.findings)


def test_miss_ladder_order_and_tier_iii_block():
    state = plan_miss_ladder(completed=["verify_pubkey"], proposed_retry="wrapped_ct")
    assert state.next_step == "d1_complement"
    assert state.blocked and "wrapped_ct" in state.blocked[0]
    assert list(LADDER)[0] == "verify_pubkey"
    assert LADDER[-1] == "classical_2e67"


def test_fused_distance_prior_prefers_near_fused():
    configs = [
        {"r2": 31341, "d1_lo": 0, "d1_hi": 100, "r1": 10},
        {"r2": 50000, "d1_lo": 0, "d1_hi": 100, "r1": 10},
    ]
    prior = fused_distance_prior(configs, n=135)
    assert prior.masses[0] > prior.masses[1]


def test_allocate_slot_budgets_sums_to_total():
    configs = [
        {"r2": 31341, "d1_lo": 0, "d1_hi": 10_000, "r1": 1000},
        {"r2": 32000, "d1_lo": 0, "d1_hi": 10_000, "r1": 1000},
        {"r2": 40000, "d1_lo": 0, "d1_hi": 10_000, "r1": 1000},
    ]
    out = allocate_slot_budgets(configs, total_budget=10_000, use_d1_histogram=False)
    assert sum(c["pwsk_budget"] for c in out) == 10_000
    assert all(c["pwsk_budget"] >= 1 for c in out)
    # Nearest-FUSED slot should not get less than a far slot when widths equal.
    assert out[0]["pwsk_budget"] >= out[2]["pwsk_budget"]


def test_allocate_largest_remainder_exact_with_uneven_widths():
    configs = [
        {"r2": 31341, "d1_lo": 0, "d1_hi": 1_000_000, "r1": 1000},
        {"r2": 31342, "d1_lo": 0, "d1_hi": 10, "r1": 1000},
    ]
    out = allocate_slot_budgets(configs, total_budget=1000, use_d1_histogram=False)
    assert sum(c["pwsk_budget"] for c in out) == 1000
    assert out[0]["pwsk_budget"] > out[1]["pwsk_budget"]



def test_seal_and_validate_minimal_export(tmp_path):
    out = tmp_path / "gpu_d1"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "export_ctheory_gpu_d1.py"),
            "--puzzle",
            "135",
            "--tier",
            "minimal",
            "--d1-preset",
            "high_n_minmax",
            "-o",
            str(out),
        ],
        check=True,
        cwd=ROOT,
    )
    manifest = json.loads((out / "manifest.json").read_text())
    sealed = seal_manifest_for_gpu(manifest, puzzle=135)
    assert sealed["slot_contract"]["version"] == SLOT_CONTRACT_VERSION
    assert sealed["bec"]["manifest_sha256"]
    assert sealed["tier_discipline"]["ok"] is True
    report = validate_manifest(sealed)
    assert report.ok

    # PWSK annotation preserves slot count
    annotated = annotate_manifest_budgets(sealed, total_budget=1000)
    assert annotated["pwsk"]["enabled"] is True
    assert len(annotated["configs"]) == len(sealed["configs"])


def test_validate_rejects_wrapped_manifest():
    manifest = attach_contract_metadata({
        "puzzle": 135,
        "d1_preset": "full",
        "configs": [{
            "id": 0,
            "r2": 1,
            "c2": 0,
            "delta2": 0,
            "r1": 10,
            "c1": 2,
            "d1_lo": 0,
            "d1_hi": 99,
            "d1_preset": "full",
            "algorithm": "wrapped_ct",
        }],
        "bec": {"schema_version": "1.0.0", "sigma": {"x": 1}, "manifest_sha256": "abc"},
    })
    report = validate_manifest(manifest)
    assert not report.ok
    assert any(f.code == "wrapped_on_hotpath" for f in report.findings)


def test_contract_banner_mentions_layers():
    text = contract_banner()
    assert "sigma" in text and "hunt_slot" in text and "bec" in text


def test_unified_runbook_validates():
    from agentflow.runbook import load

    rb = load(str(ROOT / "examples/ctheory_unified_hunt_runbook.json"))
    problems = rb.validate()
    assert problems == []
    assert rb.name == "ctheory_unified_hunt"
    ids = [s.id for s in rb.steps]
    assert "declare_contract" in ids
    assert "export_gpu_d1" in ids
    assert "allocate_pwsk" in ids
    assert "gate_manifest" in ids
    assert "verify_or_ladder" in ids


def test_gate_cli_deny_and_methods():
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts/gate_unified_hunt.py"), "--deny-list"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "wrapped_ct" in r.stdout
    bad = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/gate_unified_hunt.py"),
            "--methods",
            "wrapped_ct",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 2
