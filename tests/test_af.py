"""Tests for the AgentFlow language (.af)."""

from __future__ import annotations

import pytest

from agentflow.af_compile import compile_text
from agentflow.af_gates import evaluate_gate, evaluate_gates
from agentflow.af_parser import parse_text
from agentflow.context import ProcessResult, RunContext
from agentflow.gates import guard_from_spec, gates_for_component
from agentflow.harness import Harness
from agentflow.schema import Component, Spec


DEPLOY_AF = """
component set_version {
  responsibility: "Pin version"
  do: set(version = "1.4.2")
  gate: exists version
  gate: version == "1.4.2"
}

component run_tests {
  responsibility: "Run tests"
  depends_on: set_version
  do: shell("true")
  gate: exit == 0
}

component tests_passed {
  responsibility: "Gate"
  depends_on: run_tests
  gate: exists run_tests.exit
  gate: run_tests.exit == 0
}

component finish {
  responsibility: "Done"
  depends_on: tests_passed
  do: noop()
  gate: exists version
}

flow deploy {
  set_version -> run_tests -> tests_passed -> finish
}
"""


def test_parse_deploy_program():
    program = parse_text(DEPLOY_AF, source="test.af")
    assert len(program.components) == 4
    assert program.components["run_tests"].gates == ["exit == 0"]
    assert len(program.components["tests_passed"].gates) == 2
    assert program.flows[0].stages == [
        "set_version",
        "run_tests",
        "tests_passed",
        "finish",
    ]


def test_gates_stored_on_spec_components():
    bundle = compile_text(DEPLOY_AF)
    assert bundle.spec.components["finish"].gates == ["exists version"]
    assert len(bundle.spec.components["set_version"].gates) == 2


def test_compile_registry_and_unified_guard():
    bundle = compile_text(DEPLOY_AF)
    assert len(bundle.registry) == 4
    assert bundle.guard is not None
    # Every component with gates is covered by the same guard.
    for name, comp in bundle.spec.components.items():
        if comp.gates:
            assert name in {"set_version", "run_tests", "tests_passed", "finish"}


def test_harness_runs_deploy_flow_with_gates():
    bundle = compile_text(DEPLOY_AF)
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    report = harness.run_flow("deploy", RunContext())
    assert report.passed
    assert all(o.status == "passed" for o in report.outcomes)


def test_harness_auto_guard_from_spec_without_explicit_guard():
    bundle = compile_text(DEPLOY_AF)
    harness = Harness(bundle.spec, registry=bundle.registry)
    assert harness.guard is not None
    report = harness.run_flow("deploy", RunContext())
    assert report.passed


def test_gate_fails_on_bad_exit():
    bad = DEPLOY_AF.replace('shell("true")', 'shell("false")')
    bundle = compile_text(bad)
    harness = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True)
    report = harness.run_flow("deploy", RunContext())
    assert not report.passed
    failed = [o for o in report.outcomes if o.status == "failed"]
    assert failed and failed[0].action == "run_tests"


def test_gate_only_component_uses_noop_plus_guard():
    bundle = compile_text(DEPLOY_AF)
    fn = bundle.registry.get("tests_passed")
    ctx = RunContext()
    ctx.set("run_tests", {"exit": 0})
    result = fn(ctx)
    assert result.ok
    ok, _ = bundle.guard("tests_passed", result, ctx)  # type: ignore[misc]
    assert ok


def test_finish_gate_fails_without_version():
    bundle = compile_text(DEPLOY_AF)
    harness = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True)
    ctx = RunContext()
    outcome = harness.run_action("finish", ctx)
    assert outcome.status == "failed"
    assert "exists version" in (outcome.reason or "")


def test_multiple_gates_and_exists():
    ctx = RunContext()
    ctx.set("run_tests", {"exit": 0})
    result = ProcessResult(action="tests_passed", ok=True, output={"noop": True})
    ok, _ = evaluate_gates(
        ["exists run_tests.exit", "run_tests.exit == 0"],
        "tests_passed",
        result,
        ctx,
    )
    assert ok
    ok, msg = evaluate_gate("exists missing", "x", result, ctx)
    assert not ok
    assert "exists" in msg


def test_gates_from_verify_lines():
    comp = Component(
        name="x",
        verify=["gate: exit == 0", "human-readable contract"],
        gates=["version == 1"],
    )
    assert gates_for_component(comp) == ["version == 1", "exit == 0"]


def test_guard_from_spec_toml_roundtrip():
    bundle = compile_text(DEPLOY_AF)
    toml = bundle.spec.to_toml()
    spec = Spec.from_toml(toml)
    guard = guard_from_spec(spec)
    assert guard is not None
    assert len(gates_for_component(spec.components["run_tests"])) == 1


def test_unknown_dep_is_rejected():
    with pytest.raises(ValueError, match="unknown depends_on"):
        compile_text(
            """
            component a {
              responsibility: "x"
              depends_on: missing
            }
            component b {
              responsibility: "y"
              depends_on: a
            }
            flow f {
              a -> b
            }
            """,
            source="bad.af",
        )
