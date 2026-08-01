"""Tests for life-framework operational adapters."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentflow.af_compile import compile_file
from agentflow.af_typecheck import typecheck_program
from agentflow.af_parser import parse_file
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.life_adapters import build_life_adapter, has_life_adapter

ROOT = Path(__file__).resolve().parents[1]
INIT_AF = ROOT / "life" / "operational" / "init_framework.af"
SECURITY_AF = ROOT / "life" / "operational" / "security_matrix.af"


def test_life_do_compiles():
    program = parse_file(str(INIT_AF))
    assert not typecheck_program(program)
    bundle = compile_file(str(INIT_AF))
    assert bundle.spec.components["BEGIN_GATEWAY_ZERO_TRANSFER"].kind == "life"


def test_init_adapters_registered():
    assert has_life_adapter("BEGIN_GATEWAY_ZERO_TRANSFER")
    assert has_life_adapter("SECTION_1_INITIALIZATION_FRAMEWORK")
    assert has_life_adapter("KEY_MANAGEMENT")
    assert has_life_adapter("SECTION_2_SECURITY_MATRIX")


def test_gateway_adapter_writes_marker(tmp_path):
    ctx = RunContext()
    ctx.set("_life_workdir", str(tmp_path))
    result = build_life_adapter("BEGIN_GATEWAY_ZERO_TRANSFER")(ctx)
    assert result.ok
    assert result.output["exit"] == 0
    assert "[BEGIN_GATEWAY_ZERO_TRANSFER]" in result.output["stdout"]
    assert (tmp_path / "gateway" / "primary.marker").is_file()


def test_memory_buffer_adapter_allocates():
    ctx = RunContext()
    build_life_adapter("BEGIN_GATEWAY_ZERO_TRANSFER")(ctx)
    build_life_adapter("CRYPTO_UNIFORM_NET_ENABLE")(ctx)
    build_life_adapter("ZERO_ENCRYPT_WAIT_HASH")(ctx)
    build_life_adapter("INIT_87_SECURE_FORWARD")(ctx)
    build_life_adapter("INIT_6j_VERIFY_7_CHAIN")(ctx)
    result = build_life_adapter("INIT_8Z_MEMORY_BUFFER")(ctx)
    assert result.ok
    assert result.output["buffer_bytes"] == 1024 * 256


def test_init_framework_operational_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTFLOW_LIFE_WORKDIR", str(tmp_path))
    bundle = compile_file(str(INIT_AF))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "init_framework_operational", RunContext()
    )
    assert report.passed, report.summary
    assert len(report.outcomes) == 13
    assert (tmp_path / "gateway" / "primary.marker").is_file()
    assert (tmp_path / "crypto" / "session.key").is_file()


def test_unknown_life_adapter_raises():
    with pytest.raises(KeyError):
        build_life_adapter("NOT_A_REAL_COMPONENT")


def test_security_matrix_requires_init_crypto(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTFLOW_LIFE_WORKDIR", str(tmp_path))
    bundle = compile_file(ROOT / "life" / "operational" / "security_matrix.af")
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "security_matrix_operational", RunContext()
    )
    assert not report.passed
    assert "§1 crypto" in (report.outcomes[0].reason or "")


def test_security_matrix_operational_after_init(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTFLOW_LIFE_WORKDIR", str(tmp_path))
    combined = compile_file(ROOT / "life" / "operational" / "init_security.af")
    report = Harness(combined.spec, registry=combined.registry, guard=combined.guard).run_flow(
        "init_then_security_operational", RunContext()
    )
    assert report.passed, report.summary
    assert len(report.outcomes) == 26
    assert (tmp_path / "security" / "keys" / "master.key").is_file()
    assert (tmp_path / "security" / "hashes" / "baseline.json").is_file()
