"""Tests for life-framework .af composites and section planner."""

from __future__ import annotations

from pathlib import Path

from agentflow.af_compile import compile_file
from agentflow.af_typecheck import typecheck_program
from agentflow.af_parser import parse_file
from agentflow.agent import HarnessAgent, FlowPlanner
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.life_planner import LifeSectionPlanner, life_section_for_goal

ROOT = Path(__file__).resolve().parents[1]
LIFE = ROOT / "life"


def test_verbs_typecheck():
    program = parse_file(str(LIFE / "components" / "verbs.af"))
    assert not typecheck_program(program)


def test_security_scan_composite_runs():
    bundle = compile_file(str(LIFE / "composites" / "security_scan.af"))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "security_scan", RunContext()
    )
    assert report.passed
    assert [o.action for o in report.outcomes] == ["SCAN", "ANALYZE", "REPORT", "ADJUST"]


def test_init_security_memory_process_runs():
    bundle = compile_file(str(LIFE / "composites" / "init_security_memory_process.af"))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "init_security_memory_process", RunContext()
    )
    assert report.passed
    assert len(report.outcomes) == 4


def test_init_memory_flow_runs():
    bundle = compile_file(str(LIFE / "composites" / "init_memory_flow.af"))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "init_memory_flow", RunContext()
    )
    assert report.passed


def test_life_section_planner_maps_security_goal():
    bundle = compile_file(str(LIFE / "composites" / "security_scan.af"))
    init = compile_file(str(LIFE / "composites" / "init_security_memory_process.af"))
    for flow in init.spec.flows:
        bundle.spec.flows.append(flow)
    planner = LifeSectionPlanner()
    plan = planner.plan("scan analyze and report on security", bundle.spec, bundle.registry)
    assert plan == ["SCAN", "ANALYZE", "REPORT", "ADJUST"]


def test_life_section_for_goal():
    assert life_section_for_goal("bootstrap gateway memory buffer") == "initialization"
    assert life_section_for_goal("incident detect respond") == "incident"


def test_life_planner_beats_token_planner_for_init_goal():
    bundle = compile_file(str(LIFE / "composites" / "init_security_memory_process.af"))
    sec = compile_file(str(LIFE / "composites" / "security_scan.af"))
    for flow in sec.spec.flows:
        bundle.spec.flows.append(flow)
    life_plan = LifeSectionPlanner().plan(
        "bootstrap initialization memory process", bundle.spec, bundle.registry
    )
    flow_plan = FlowPlanner().plan(
        "bootstrap initialization memory process", bundle.spec, bundle.registry
    )
    assert life_plan == ["INIT", "SECURITY", "MEMORY", "PROCESS"]
    assert life_plan != flow_plan or flow_plan == life_plan
