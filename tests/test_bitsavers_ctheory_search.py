"""Offline tests for the bitsavers C-Theory IndexByDate search agent."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import research.scans.search_bitsavers_ctheory as sbc

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "bitsavers"
SCRIPT = ROOT / "research" / "scans" / "search_bitsavers_ctheory.py"


def test_exact_ctheory_not_confused_with_basic_theory():
    assert sbc.classify_path("ibm/sage/Basic_Theory_Of_Digital_Computers_Vol1_Jan57.pdf") == []
    assert sbc.classify_path("rand/ipl/P-868_The_Logic_Theory_Machine_Jul56.pdf") == []


def test_exact_ctheory_and_related_classification():
    assert "exact_ctheory" in sbc.classify_path(
        "research/ctheory/C-Theory_Hierarchical_Cubic_Decomposition.pdf"
    )
    assert "exact_ctheory" in sbc.classify_path("research/misc/Notes_On_CTheory_And_ECDLP.pdf")
    assert "cubic" in sbc.classify_path("mit/tx-0/Daly_Thesis_Feb61_Cubic/mastersthesis.pdf")
    assert "ternary_base3" in sbc.classify_path(
        "mit/whirlwind/M-series/M-1496_Signed_Ternary_Arithmetic_May52.pdf"
    )
    assert "polynomial_structure" in sbc.classify_path(
        "mit/whirlwind/DCL-series/DCL-094_Polynomial_Factorization_Jul55.pdf"
    )
    assert "public_key_crypto" in sbc.classify_path(
        "xerox/parc/techReports/CSL-82-1_Cryptographic_Sealing_for_Information_Secrecy.pdf"
    )
    assert "factoring" in sbc.classify_path(
        "packardBell/PB-250/program_library/5001_Prime_Factor_Search_19610601.pdf"
    )


def test_daly_cubic_is_naming_collision_not_same_structure():
    paths = sbc.load_index_dir(FIXTURE_DIR)
    hits = sbc.search_indexes(paths)
    daly = [h for h in hits if "Daly_Thesis" in h.path]
    assert daly
    assert all(h.verdict == "naming_collision" for h in daly)
    assert all(h.same_structure == "no" for h in daly)


def test_ternary_and_poly_are_weak_analogues():
    paths = sbc.load_index_dir(FIXTURE_DIR)
    hits = sbc.search_indexes(paths)
    ternary = [h for h in hits if "Ternary" in h.path]
    poly = [h for h in hits if "Polynomial_Factorization" in h.path]
    assert ternary and all(h.same_structure == "partial" for h in ternary)
    assert poly and all(h.same_structure == "partial" for h in poly)


def test_structure_summary_finds_no_same_structure_yes_on_real_patterns():
    # Without the synthetic exact_ctheory fixture paths, same_structure yes is 0.
    # Fixture includes synthetic exact hits — those annotate as exact_match/yes.
    paths = sbc.load_index_dir(FIXTURE_DIR)
    hits = sbc.search_indexes(paths)
    summary = sbc.structure_summary(hits)
    assert summary["exact_ctheory"] == 2
    assert summary["same_structure_yes"] == 2  # synthetic fixture only
    assert "Qubic" in summary["conclusion"] or "qubic" in summary["conclusion"].lower()


def test_search_indexes_on_fixture():
    paths = sbc.load_index_dir(FIXTURE_DIR)
    assert "pdf" in paths
    hits = sbc.search_indexes(paths)
    exact = [h for h in hits if h.group == "exact_ctheory"]
    assert len(exact) == 2
    assert any("C-Theory" in h.path for h in exact)
    assert any("CTheory" in h.path for h in exact)
    assert not any("Basic_Theory" in h.path for h in exact)


def test_cli_offline_fixture(tmp_path: Path):
    out_json = tmp_path / "hits.json"
    out_md = tmp_path / "hits.md"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--index-dir",
            str(FIXTURE_DIR),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    data = json.loads(out_json.read_text())
    assert data["meta"]["mode"] == "offline-fixture"
    assert data["meta"]["exact_ctheory_count"] == 2
    assert data["meta"]["same_structure_yes"] == 2
    md = out_md.read_text()
    assert "Target structure" in md
    assert "naming_collision" in md


def test_runbook_validates():
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentflow",
            "runbook",
            "examples/bitsavers_ctheory_runbook.json",
            "--validate-only",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
