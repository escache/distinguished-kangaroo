"""Tests for DP gap decoder and multi-target reduction export."""

from __future__ import annotations

from pathlib import Path

from kangaroo_solver.dp_gap_decoder import decode_gap_file
from kangaroo_solver.reduction import candidate_windows, metadata_centers
from kangaroo_solver.reduction_export import export_reduction_targets, select_windows


GAP_FILE = Path("solver_data/original_binary_input.txt")


def test_metadata_centers_count():
    centers = metadata_centers()
    labels = [c[0] for c in centers]
    assert "TRAILING_138" in labels
    assert "XOR_distances" in labels


def test_decode_dp_gaps_finds_ladder_tiers():
    gap = decode_gap_file(GAP_FILE)
    assert gap.fields
    head32 = [f for f in gap.fields if f.kind == "head" and f.width_bits == 32]
    ladder_hits = {f.dp_index: f.puzzle_hits for f in head32 if f.puzzle_hits}
    assert 6 in ladder_hits or 8 in ladder_hits
    assert any(29 <= n <= 31 for hits in ladder_hits.values() for n in hits)
    assert any(label.startswith("gap_ladder_") or label.startswith("gap_DP") for label, _ in gap.centers)


def test_decode_dp11_trailing_centers():
    gap = decode_gap_file(GAP_FILE)
    labels = {label for label, _ in gap.centers}
    assert "gap_DP11_dist32" in labels
    assert "gap_DP11_rest106" in labels
    assert "gap_TRAILING_138" in labels


def test_candidate_windows_includes_gap_centers(tmp_path):
    windows = candidate_windows(max_center_bits=74, gap_file=str(GAP_FILE))
    labels = [w.label for w in windows]
    assert any("gap_" in lbl or lbl.startswith("gap:") for lbl in labels)
    assert any("±58b" in lbl for lbl in labels)


def test_select_windows_bit_filter():
    windows, gap = select_windows(bit_min=58, bit_max=74, gap_file=GAP_FILE)
    assert gap is not None
    assert windows
    for w in windows:
        assert 58 <= w.bits <= 74


def test_export_reduction_targets_all_three(tmp_path):
    manifest = export_reduction_targets(
        tmp_path / "rw",
        bit_min=58,
        bit_max=66,
        gap_file=GAP_FILE,
    )
    for slug in ("block1", "signer", "puzzle135"):
        assert slug in manifest["targets"]
        assert manifest["targets"][slug]["config_count"] > 0
        target_dir = tmp_path / "rw" / slug
        assert target_dir.is_dir()
        configs = list(target_dir.glob("*.txt"))
        assert configs
        # JeanLucPons format: range_min, range_max, pubkey (3 lines)
        lines = configs[0].read_text().strip().splitlines()
        assert len(lines) == 3
        assert lines[2].startswith("02") or lines[2].startswith("03")

    assert (tmp_path / "rw" / "gap_decode.json").is_file()
    assert (tmp_path / "rw" / "manifest.json").is_file()
