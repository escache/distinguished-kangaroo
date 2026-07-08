"""Tests for CLI clustering OSINT and relation bundle export."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from kangaroo_solver.cli_clustering import (
    cluster_puzzle_by_fields,
    iter_puzzle_cluster_rows,
    link_consolidations_to_puzzle_clusters,
    summarize_extended_clustering,
)
from kangaroo_solver.relation_bundle import build_relation_bundle


def test_puzzle_clusters_unique_full_fingerprint():
    rows = list(iter_puzzle_cluster_rows(min_n=1))
    assert len(rows) == 82
    fps = {r.fingerprint for r in rows}
    assert len(fps) == 82


def test_g3_c1_clusters_cover_corpus():
    rows = list(iter_puzzle_cluster_rows(min_n=1))
    clusters = cluster_puzzle_by_fields(rows, ("g3", "c1"))
    assert sum(len(v) for v in clusters.values()) == 82


def test_extended_clustering_with_osint_files():
    data = summarize_extended_clustering(min_n=67, puzzle_proximity=50)
    assert data["puzzle_corpus"]["count"] == 82
    assert data["verdicts"]["narrowing_from_osint"] == "falsified"
    if data["coinbase_osint"]["spent_with_pubkey"]:
        assert data["coinbase_osint"]["consolidation_tx_count"] >= 0


def test_osint_links_structure():
    rows = list(iter_puzzle_cluster_rows(min_n=1))
    from kangaroo_solver.cli_clustering import iter_coinbase_osint

    coinbase = list(iter_coinbase_osint())
    if not coinbase:
        return
    links = link_consolidations_to_puzzle_clusters(rows, coinbase, puzzle_proximity=500)
    for link in links:
        assert "nearest_puzzle_n" in link
        assert link["tier"] == "II"


def test_relation_bundle_from_binary():
    path = Path("data/original_binary_input.txt")
    if not path.is_file():
        return
    bundle = build_relation_bundle(path, puzzle_n=135)
    assert bundle["layer"] == "L3"
    assert bundle["prompt"] == "any relation?"
    assert len(bundle["dp_points"]) >= 1
    assert bundle["verify"]["trailing_is_k135"] is False
    assert bundle["ctheory_hypothesis"]["hypothesis_fp"]


def test_analyze_cli_clustering_script():
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "audit.md"
        js = Path(tmp) / "audit.json"
        subprocess.run(
            ["python3", "analyze_cli_clustering.py", "-o", str(md), "--json", str(js)],
            check=True,
            cwd=Path(__file__).resolve().parent.parent,
        )
        data = json.loads(js.read_text())
        assert data["puzzle_corpus"]["count"] == 82


def test_export_relation_bundle_script():
    path = Path("data/original_binary_input.txt")
    if not path.is_file():
        return
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "relation_bundle.json"
        subprocess.run(
            ["python3", "export_relation_bundle.py", str(path), "-o", str(out)],
            check=True,
            cwd=Path(__file__).resolve().parent.parent,
        )
        data = json.loads(out.read_text())
        assert data["schema_version"] == "1.0.0"
