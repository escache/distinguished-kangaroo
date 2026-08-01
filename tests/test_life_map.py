"""Tests for integrated system map → .af compilation."""

from __future__ import annotations

from pathlib import Path

from agentflow.af_compile import compile_file
from agentflow.af_parser import parse_file
from agentflow.af_typecheck import typecheck_program
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.life_map import compile_map_file, parse_map_text

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "life" / "map" / "integrated_system.map"
BLUEPRINT = ROOT / "life" / "map" / "comprehensive_blueprint.map"
GENERATED = ROOT / "life" / "generated" / "integrated_system.af"


def test_parse_integrated_map_counts():
    system = parse_map_text(MAP.read_text(encoding="utf-8"), source=str(MAP))
    assert len(system.sections) == 10
    assert len(system.entries) == 59
    assert len(system.flows) == 4
    names = {e.name for e in system.entries}
    assert "INTEGRATION_MASTER_CONTROL" in names
    assert "ZERO_ENCRYPT_WAIT_HASH" in names


def test_relay_kinds_preserved():
    system = parse_map_text(MAP.read_text(encoding="utf-8"))
    by_name = {e.name: e for e in system.entries}
    assert by_name["BUFFER_VERIFY_SEQUENCE"].relay == "verification"
    assert by_name["BUFFER_TRANSFER_ARRAY"].relay == "balance"
    assert by_name["KEY_UNIFORM_VERIFY_642"].relay == "verification_relay"
    assert by_name["BEGIN_GATEWAY_ZERO_TRANSFER"].relay == "check"


def test_compile_map_generates_typecheckable_af(tmp_path):
    out = tmp_path / "system.af"
    compile_map_file(MAP, output=out)
    program = parse_file(str(out))
    assert len(program.components) == 59
    assert not typecheck_program(program)


def test_integration_flows_run():
    compile_map_file(MAP, output=GENERATED)
    bundle = compile_file(str(GENERATED))
    for flow in bundle.spec.flows:
        report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
            flow.name, RunContext()
        )
        assert report.passed, f"{flow.name}: {report.summary}"


def test_parse_comprehensive_blueprint():
    system = parse_map_text(BLUEPRINT.read_text(encoding="utf-8"), source=str(BLUEPRINT))
    assert system.dialect == "blueprint"
    assert len(system.sections) == 24
    assert len(system.entries) == 104
    assert len(system.flows) == 25
    by_name = {e.name: e for e in system.entries}
    assert "BEGIN_GATEWAY_ZERO_TRANSFER" in by_name
    assert by_name["ZERO_ENCRYPT_WAIT_HASH"].steps
    assert by_name["PRIMARY_INITIALIZATION"].parent.startswith("SECTION_1_")


def test_comprehensive_blueprint_compiles_and_runs(tmp_path):
    out = tmp_path / "blueprint.af"
    compile_map_file(BLUEPRINT, output=out)
    program = parse_file(str(out))
    assert len(program.components) == 104
    assert not typecheck_program(program)
    bundle = compile_file(str(out))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "flow_init_security_memory_bootstrap", RunContext()
    )
    assert report.passed
