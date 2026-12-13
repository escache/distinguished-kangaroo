"""Tests for scripts/feasibility_report.py."""

from __future__ import annotations

import math

from scripts.feasibility_report import (
    _fmt_cost,
    build_report,
    kangaroo_target_report,
    render_text,
)


def test_puzzle140_kangaroo_ops_near_2_70():
    row = kangaroo_target_report(140, gpu_name="RTX 4090", num_gpus=1)
    assert row.ops is not None
    assert 69.0 <= math.log2(row.ops) <= 71.0
    assert row.gpu is not None


def test_twenty_gpus_still_years_for_140():
    row = kangaroo_target_report(140, gpu_name="RTX 4090", num_gpus=20)
    assert row.gpu is not None
    assert row.gpu.wall_years > 1.0


def test_millions_cost_format():
    assert _fmt_cost(2_500_000) == "$2.50M"


def test_render_includes_note():
    text = render_text(build_report(gpu_name="RTX 4090", num_gpus=20, puzzles=[140]))
    assert "Feasibility report" in text
    assert "#140" in text
    assert "PUZZLE_STATUS" in text
