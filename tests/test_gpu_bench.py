"""Tests for solver benchmark log parsing and measured-throughput ETAs."""

from __future__ import annotations

import json

import pytest

from kangaroo_solver.gpu_bench import (
    default_slot_ops,
    eta_hours,
    load_measured_gops,
    parse_gpus,
    parse_log,
    parse_speeds,
    report,
    steady_state,
    write_report,
)
from kangaroo_solver.gpu_cost import has_turbo_kernel

RC_LOG = """
CUDA devices: 2, CUDA driver/runtime: 12.8/12.8
GPU 0: NVIDIA GeForce RTX 4090, 23.99 GB, 128 CUs, cap 8.9, PCI 1, L2 size: 73728 KB
GPU 0: turbo kernel is enabled!
GPU 1: NVIDIA A100-SXM4-80GB, 79.14 GB, 108 CUs, cap 8.0, PCI 2, L2 size: 40960 KB
GPU 1: use 3.x version of RCKangaroo to get better performance!
Total GPUs for work: 2
Solving point: Range 76 bits, DP 16, start...
BENCH: Speed: 9000 MKeys/s, Err: 0, DPs: 1K/8K, Time: 0d:00h:00m/0d:00h:03m
BENCH: Speed: 12000 MKeys/s, Err: 0, DPs: 2K/8K, Time: 0d:00h:01m/0d:00h:03m
BENCH: Speed: 14500 MKeys/s, Err: 0, DPs: 4K/8K, Time: 0d:00h:02m/0d:00h:03m
BENCH: Speed: 14300 MKeys/s, Err: 0, DPs: 6K/8K, Time: 0d:00h:03m/0d:00h:03m
"""

PSC_LOG = """
GPU 0: NVIDIA GeForce RTX 5090, 31.84 GB, 170 CUs, cap 12.0, PCI 1, L2 size: 98304 KB
GPU 0: turbo kernel is enabled!
  Speed: 2.80 GKeys/s | Time: 0d 00h 00m | Wave #1
  Speed: 3.10 GKeys/s | Time: 0d 00h 01m | Wave #2
  Speed: 3.30 GKeys/s | Time: 0d 00h 02m | Wave #3
"""


def test_parse_rckangaroo_speeds_converts_mkeys_to_gkeys():
    assert parse_speeds(RC_LOG, "rckangaroo") == [9.0, 12.0, 14.5, 14.3]


def test_parse_psckangaroo_speeds_reads_gkeys():
    assert parse_speeds(PSC_LOG, "psckangaroo") == [2.8, 3.1, 3.3]


def test_parse_speeds_rejects_unknown_solver():
    with pytest.raises(ValueError):
        parse_speeds(RC_LOG, "bsgs")


def test_parse_gpus_reads_capability_and_turbo_flag():
    gpus = parse_gpus(RC_LOG)
    assert [g.compute_cap for g in gpus] == [89, 80]
    assert [g.turbo for g in gpus] == [True, False]
    assert gpus[0].turbo_capable and not gpus[1].turbo_capable
    assert gpus[1].name == "NVIDIA A100-SXM4-80GB"


def test_steady_state_drops_warmup_but_never_everything():
    assert steady_state([1.0, 2.0, 3.0, 4.0]) == [3.0, 4.0]
    assert steady_state([1.0]) == [1.0]


def test_parse_log_medians_steady_state_samples():
    result = parse_log(RC_LOG, "rckangaroo")
    assert result.gops == pytest.approx(14.4)
    assert result.gpu_count == 2
    assert result.gops_per_gpu == pytest.approx(7.2)


def test_parse_log_without_speed_lines_raises():
    with pytest.raises(ValueError):
        parse_log("GPUs started...\n", "rckangaroo")


def test_eta_hours_matches_hand_calculation():
    # 3.6e13 ops at 10 GKeys/s = 3600 s = 1 hour.
    assert eta_hours(3.6e13, 10.0) == pytest.approx(1.0)


def test_eta_hours_rejects_zero_throughput():
    with pytest.raises(ValueError):
        eta_hours(1e12, 0.0)


def test_report_projects_puzzle135_tiers(tmp_path):
    # R1 of the #135 minimal-tier (TRAILING) D1 slot: one slot is ~2^47 ops.
    slot_ops = default_slot_ops(29_875_324_515_263, focus_slots=96)
    assert slot_ops["focus"] == slot_ops["minimal"] * 96

    payload = report(parse_log(RC_LOG, "rckangaroo"), slot_ops=slot_ops)
    assert payload["gpu_count"] == 2
    assert payload["turbo_active"] is False
    minimal = payload["puzzle135"]["minimal"]
    assert 46 < minimal["ops_bits"] < 48
    assert minimal["wall_hours"] == pytest.approx(
        eta_hours(slot_ops["minimal"], payload["gops_total"]), rel=1e-3
    )

    out = write_report(payload, tmp_path / "nested" / "bench.json")
    assert json.loads(out.read_text())["gops_total"] == payload["gops_total"]
    assert load_measured_gops(out) == pytest.approx(14.4)


def test_load_measured_gops_tolerates_missing_or_broken_report(tmp_path):
    assert load_measured_gops(tmp_path / "absent.json") is None
    junk = tmp_path / "junk.json"
    junk.write_text("not json")
    assert load_measured_gops(junk) is None


def test_turbo_kernel_only_for_ada_and_blackwell():
    assert has_turbo_kernel("RTX 4090")
    assert has_turbo_kernel("RTX 5090")
    assert not has_turbo_kernel("A100 SXM")
    assert not has_turbo_kernel("H100 SXM")
