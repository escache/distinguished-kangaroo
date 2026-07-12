"""Tests for BEC envelope and GPU D1 export manifest wiring."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from kangaroo_solver.bec import (
    BEC_SCHEMA_VERSION,
    attest_result,
    build_bec_envelope,
    cli_partial_from_slot,
    finalize_manifest,
    manifest_digest,
    sigma_calibration,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.wrapped_export import build_minimal_slots


def test_sigma_calibration_has_tier_refs():
    sigma = sigma_calibration()
    assert sigma["d1_high_n_minmax"]["tier"] == "II"
    assert sigma["popcount_narrowing"]["status"] == "falsified"
    assert sigma["trailing_as_key"]["trailing_is_k135"] is False


def test_cli_partial_from_slot_without_d1():
    slots = build_minimal_slots(135, fused_first=True)
    partial = cli_partial_from_slot(slots[0], 135)
    assert partial["source"] == "slot"
    assert partial["pop_d1"] is None
    assert partial["mask_lo16"] is None
    assert partial["g3"] is not None
    assert partial["c1"] == slots[0]["c1"]


def test_bec_envelope_trailing_hypothesis():
    target = get_puzzle(135)
    bec = build_bec_envelope(
        n=135,
        tier="minimal",
        d1_preset="full",
        d1_phase=None,
        pubkey=target.public_key,
        address=target.address,
        k_lo=target.range_min,
        k_hi=target.range_max,
    )
    assert bec["schema_version"] == BEC_SCHEMA_VERSION
    assert bec["trailing_hypothesis"]["tier"] == "II"
    assert bec["trailing_hypothesis"]["cli_partial"]["source"] == "trailing_138"
    ham = bec["set_bits"]["trailing_hamming_baseline"]
    assert 60 <= ham["hamming_mean"] <= 75


def test_manifest_digest_stable_and_attest():
    target = get_puzzle(135)
    manifest = {
        "puzzle": 135,
        "bec": build_bec_envelope(
            n=135,
            tier="minimal",
            d1_preset="high_n_minmax",
            d1_phase=None,
            pubkey=target.public_key,
            address=target.address,
            k_lo=target.range_min,
            k_hi=target.range_max,
        ),
    }
    d1 = manifest_digest(manifest)
    finalize_manifest(manifest)
    assert manifest["bec"]["manifest_sha256"] == d1
    attest_result(manifest, result="MISS", ops_attested=2.0**47)
    assert manifest["bec"]["result"]["status"] == "MISS"
    assert manifest["bec"]["manifest_sha256"] != d1


def test_gpu_export_manifest_has_bec_and_cli_fp():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "gpu_d1"
        subprocess.run(
            [
                "python3",
                "export_ctheory_gpu_d1.py",
                "--tier",
                "minimal",
                "--d1-preset",
                "high_n_minmax",
                "-o",
                str(out),
            ],
            check=True,
            cwd=Path(__file__).resolve().parent.parent,
        )
        manifest = json.loads((out / "manifest.json").read_text())
        assert "bec" in manifest
        assert manifest["bec"]["schema_version"] == BEC_SCHEMA_VERSION
        assert manifest["bec"]["manifest_sha256"]
        assert manifest["bec"]["sigma"]["cli_fingerprint"]["tier"] == "II"
        assert manifest["bec"]["slots_searched"]
        cfg = manifest["configs"][0]
        assert "cli_partial" in cfg
        assert "hypothesis_fp" in cfg
        assert cfg["cli_partial"]["d1_band_narrow_pct"] > 50
        assert cfg["hypothesis_fp"][4] is None  # pop_d1 unknown pre-hit
