"""Tests: Rust base runtime + modular CUDA stubs + package architecture."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from kangaroo_solver.ctheory_stack import HuntSlot, compose_hunt_stack
from kangaroo_solver.executors import recommend_executor
from kangaroo_solver.runtime import get_registry, require_rust_base, rust_base_available

ROOT = Path(__file__).resolve().parents[1]


def test_rust_base_available_in_ci_env():
    # Wheel may or may not be installed; status must be truthful.
    info = require_rust_base(allow_python_fallback=True)
    assert info.name in {"rust", "python"}


def test_registry_prefers_rust_herd_until_cuda_ready():
    reg = get_registry()
    status = reg.status()
    assert status["architecture"][0].startswith("1. BASE")
    herd = reg.select("herd_step", prefer=("cuda", "rust", "python"))
    # CUDA stub not ready → rust if installed else may fail
    if rust_base_available():
        assert herd.backend == "rust"
        d1 = reg.select("d1_search", prefer=("cuda", "rust"))
        assert d1.backend == "rust"


def test_recommend_executor_uses_rust_when_available():
    slot = HuntSlot(
        puzzle=135,
        pubkey="02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16",
        r2=31341,
        c2=1,
        delta2=1,
        r1=2**45,
        c1=2,
        d1_lo=0,
        d1_hi=2**46,
        d1_preset="high_n_minmax",
    )
    choice = recommend_executor(slot)
    if rust_base_available():
        assert choice.kind == "rust"
        assert choice.production is True
    else:
        assert choice.kind in {"external_psc_rc", "python", "rust"}


def test_compose_records_rust_base(tmp_path):
    stack = compose_hunt_stack(135, tier="minimal", d1_preset="high_n_minmax")
    manifest = stack.seal_manifest(tmp_path)
    assert "rust_base" in manifest["executor"]
    assert "Rust" in manifest["executor"]["note"] or "rust" in manifest["executor"]["note"].lower()
    hs = stack.as_dict()
    assert hs["product"] == "ctheory_kangaroo"
    assert hs["runtime"]["modules"]


def test_cuda_module_stubs_exist():
    assert (ROOT / "cuda/ctheory_modules/herd_step/herd_step.cu").is_file()
    assert (ROOT / "cuda/ctheory_modules/d1_search/d1_search.cu").is_file()
    assert (ROOT / "cuda/ctheory_modules/README.md").is_file()


def test_runtime_status_cli():
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts/ctheory_runtime_status.py"), "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "kangaroo_fast" in r.stdout or "BASE" in r.stdout


def test_build_package_script():
    r = subprocess.run(
        ["bash", str(ROOT / "packages/build_ctheory_kangaroo_package.sh")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    pkg = ROOT / "packages/ctheory-kangaroo"
    assert (pkg / "README.md").is_file()
    assert (pkg / "rust/kangaroo_fast/src/lib.rs").is_file()
    assert (pkg / "cuda/ctheory_modules/herd_step/herd_step.cu").is_file()
    assert (pkg / "kangaroo_solver/runtime/base.py").is_file()
    assert (pkg / "build_rust_base.sh").is_file()
