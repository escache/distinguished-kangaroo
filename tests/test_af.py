"""Tests for the AgentFlow language (.af)."""

from __future__ import annotations

import pytest

from agentflow.af_compile import compile_text
from agentflow.af_gates import evaluate_gate
from agentflow.af_parser import parse_text
from agentflow.context import ProcessResult, RunContext
from agentflow.harness import Harness


DEPLOY_AF = """
component set_version {
  responsibility: "Pin version"
  do: set(version = "1.4.2")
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
  gate: run_tests.exit == 0
}

component finish {
  responsibility: "Done"
  depends_on: tests_passed
  do: noop()
}

flow deploy {
  set_version -> run_tests -> tests_passed -> finish
}
"""


def test_parse_deploy_program():
    program = parse_text(DEPLOY_AF, source="test.af")
    assert len(program.components) == 4
    assert program.components["run_tests"].gate == "exit == 0"
    assert program.flows[0].stages == [
        "set_version",
        "run_tests",
        "tests_passed",
        "finish",
    ]


def test_compile_registry_has_real_processes():
    bundle = compile_text(DEPLOY_AF)
    assert len(bundle.registry) == 4
    assert bundle.guard is not None


def test_harness_runs_deploy_flow_with_gates():
    bundle = compile_text(DEPLOY_AF)
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    report = harness.run_flow("deploy", RunContext())
    assert report.passed
    assert all(o.status == "passed" for o in report.outcomes)


def test_gate_fails_on_bad_exit():
    bad = DEPLOY_AF.replace('shell("true")', 'shell("false")')
    bundle = compile_text(bad)
    harness = Harness(
        bundle.spec,
        registry=bundle.registry,
        guard=bundle.guard,
        stop_on_failure=True,
    )
    report = harness.run_flow("deploy", RunContext())
    assert not report.passed
    failed = [o for o in report.outcomes if o.status == "failed"]
    assert failed and failed[0].action == "run_tests"


def test_gate_expression_on_context():
    ctx = RunContext()
    ctx.set("run_tests", {"exit": 0})
    result = ProcessResult(action="tests_passed", ok=True, output={})
    ok, _ = evaluate_gate("run_tests.exit == 0", "tests_passed", result, ctx)
    assert ok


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
