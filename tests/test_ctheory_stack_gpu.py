"""Tests for modular C-Theory stack (Rust base → CUDA stubs)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from kangaroo_solver.ctheory_stack import (
    CubicLayerIndex,
    HuntSlot,
    TierSurface,
    compose_hunt_stack,
)
from kangaroo_solver.ctheory_stack.shortcuts import apply_shortcuts
from kangaroo_solver.executors import (
    build_gpu_command,
    prefer_gpu_solver,
    recommend_executor,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.runtime import rust_base_available

ROOT = Path(__file__).resolve().parents[1]


def test_cli_index_roundtrip():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    cli = CubicLayerIndex.encode(k, 130)
    assert cli.reconstruct() == k
    assert cli.verify(p.public_key)


def test_tier_surface_narrows_r2():
    sigma = TierSurface.for_puzzle(135, r2_preset="two_phase")
    r2s = sigma.narrow_r2()
    assert 1000 < len(r2s) < 2000


def test_recommend_executor_prefers_rust_base():
    slot = HuntSlot(
        puzzle=135,
        pubkey="02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16",
        r2=31341,
        c2=1,
        delta2=1,
        r1=10**13,
        c1=2,
        d1_lo=0,
        d1_hi=2**90,
        d1_preset="high_n_minmax",
    )
    choice = recommend_executor(slot)
    if rust_base_available():
        assert choice.kind == "rust"
        assert choice.production is True
    else:
        assert choice.kind in {"external_psc_rc", "python", "rust"}


def test_build_bridge_command_psc_flags():
    slot = HuntSlot(
        puzzle=135,
        pubkey="02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16",
        r2=31341,
        c2=1,
        delta2=1,
        r1=2**45,
        c1=2,
        d1_lo=100,
        d1_hi=10**12,
        d1_preset="full",
    )
    cmd, dp, bits = build_gpu_command(slot, solver="psckangaroo", gpu="0")
    assert cmd.startswith("psckangaroo")
    assert "-concurrent 1" in cmd
    assert dp >= 14


def test_compose_minimal_stack(tmp_path):
    stack = compose_hunt_stack(135, tier="minimal", d1_preset="high_n_minmax")
    assert stack.plan.count >= 1
    manifest = stack.seal_manifest(tmp_path)
    assert "rust_base" in manifest["executor"]
    assert (tmp_path / "manifest.json").is_file()
    jobs = stack.write_gpu_configs(tmp_path)
    assert jobs
    assert jobs[0].solver == prefer_gpu_solver()


def test_shortcut_skips_when_solved(tmp_path):
    stack = compose_hunt_stack(135, tier="minimal", d1_preset="high_n_minmax")
    solved = tmp_path / "SOLVED.txt"
    solved.write_text("private_key=deadbeef\n")
    plan2, notes = apply_shortcuts(stack.plan, solved_path=solved)
    assert plan2.count == 0
    assert any(n.code == "solved_exists" for n in notes)


def test_compose_cli():
    r = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/compose_gpu_hunt_stack.py"),
            "--tier",
            "minimal",
            "--d1-preset",
            "high_n_minmax",
            "-o",
            str(ROOT / "output" / "ctheory_gpu_d1_stack_test"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
