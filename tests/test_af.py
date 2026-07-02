"""Tests for the AgentFlow language (.af)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from agentflow.af_compile import compile_file, compile_text
from agentflow.af_gates import evaluate_gate, evaluate_gates
from agentflow.af_parser import parse_text
from agentflow.context import ProcessResult, RunContext
from agentflow.gates import guard_from_spec, gates_for_component
from agentflow.harness import Harness
from agentflow.schema import Component, Spec
from agentflow.spec_loader import load_bundle

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


DEPLOY_AF = """
component set_version {
  responsibility: "Pin version"
  do: set(version = "1.4.2")
  produces: version
  gate: exists version
  gate: version == "1.4.2"
}

component run_tests {
  responsibility: "Run tests"
  depends_on: set_version
  do: shell("true")
  produces: exit, stdout, stderr
  gate: run_tests.exit == 0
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
    assert program.components["run_tests"].gate_exprs == ["run_tests.exit == 0"]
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


def test_impl_stored_on_spec_components():
    bundle = compile_text(DEPLOY_AF)
    assert bundle.spec.components["run_tests"].impl == 'shell("true")'
    assert bundle.spec.components["tests_passed"].impl == ""


def test_compile_registry_and_unified_guard():
    bundle = compile_text(DEPLOY_AF)
    assert len(bundle.registry) == 4
    assert bundle.guard is not None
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


def test_gate_fails_when_process_succeeds():
    src = """
component set_version {
  responsibility: "bad pin"
  do: set(version = "1.4.2")
  produces: version
  gate: version == "9.9.9"
}

component finish {
  responsibility: "done"
  depends_on: set_version
  do: noop()
}

flow deploy {
  set_version -> finish
}
"""
    bundle = compile_text(src)
    harness = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True)
    report = harness.run_flow("deploy", RunContext())
    assert not report.passed
    failed = [o for o in report.outcomes if o.status == "failed"][0]
    assert failed.action == "set_version"
    assert "gate failed" in (failed.reason or "")


def test_gate_only_component_fails_in_flow():
    src = """
component run_tests {
  responsibility: "fake tests"
  do: shell("true")
  produces: exit
}

component tests_passed {
  responsibility: "gate"
  depends_on: run_tests
  gate: run_tests.exit == 99
}

component finish {
  responsibility: "done"
  depends_on: tests_passed
  do: noop()
}

flow f {
  run_tests -> tests_passed -> finish
}
"""
    bundle = compile_text(src)
    report = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True).run_flow(
        "f", RunContext()
    )
    assert not report.passed
    gate_outcome = [o for o in report.outcomes if o.action == "tests_passed"][0]
    assert gate_outcome.status == "failed"
    assert "gate failed" in (gate_outcome.reason or "")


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


def test_second_gate_in_and_fails():
    ctx = RunContext()
    ctx.set("run_tests", {"exit": 1})
    result = ProcessResult(action="tests_passed", ok=True, output={"noop": True})
    ok, msg = evaluate_gates(
        ["exists run_tests.exit", "run_tests.exit == 0"],
        "tests_passed",
        result,
        ctx,
    )
    assert not ok
    assert "run_tests.exit" in msg


def test_gate_contains():
    ctx = RunContext()
    ctx.set("build", {"stdout": "building artifact", "exit": 0})
    result = ProcessResult(action="health", ok=True, output={"noop": True})
    ok, _ = evaluate_gate('build.stdout contains "building"', "health", result, ctx)
    assert ok
    ok, msg = evaluate_gate('build.stdout contains "missing"', "health", result, ctx)
    assert not ok
    assert "does not contain" in msg


def test_gate_comparison_operators():
    ctx = RunContext()
    ctx.set("n", 5)
    result = ProcessResult(action="x", ok=True, output={})
    for expr, expected in [
        ("n == 5", True),
        ("n != 3", True),
        ("n > 2", True),
        ("n < 10", True),
        ("n >= 5", True),
        ("n <= 5", True),
        ("n == 99", False),
    ]:
        ok, _ = evaluate_gate(expr, "x", result, ctx)
        assert ok is expected, expr


def test_gate_compare_cross_ref_balance():
    ctx = RunContext()
    ctx.set("BUFFER_ZONE_PROTOCOL", {"exit": 0, "stdout": "ok"})
    result = ProcessResult(action="PROCESS_X_VERIFY_28", ok=True, output={"exit": 0})
    ok, msg = evaluate_gate(
        "PROCESS_X_VERIFY_28.exit == BUFFER_ZONE_PROTOCOL.exit",
        "PROCESS_X_VERIFY_28",
        result,
        ctx,
    )
    assert ok, msg
    ctx.set("BUFFER_ZONE_PROTOCOL", {"exit": 1})
    ok, msg = evaluate_gate(
        "PROCESS_X_VERIFY_28.exit == BUFFER_ZONE_PROTOCOL.exit",
        "PROCESS_X_VERIFY_28",
        result,
        ctx,
    )
    assert not ok
    assert "== 1" in msg


def test_gates_from_verify_lines():
    comp = Component(
        name="x",
        verify=["gate: exit == 0", "human-readable contract"],
        gates=["version == 1"],
    )
    assert gates_for_component(comp) == ["version == 1", "exit == 0"]


def test_guard_from_spec_toml_roundtrip_executes():
    bundle = compile_text(DEPLOY_AF)
    toml = bundle.spec.to_toml()
    spec = Spec.from_toml(toml)
    guard = guard_from_spec(spec)
    assert guard is not None
    assert len(gates_for_component(spec.components["run_tests"])) == 1
    assert spec.components["run_tests"].impl == 'shell("true")'

    restored = load_bundle_from_spec_toml(toml)
    harness = Harness(restored.spec, registry=restored.registry, guard=restored.guard)
    report = harness.run_flow("deploy", RunContext())
    assert report.passed


def load_bundle_from_spec_toml(toml: str):
    from agentflow.af_compile import AfBundle, registry_from_spec
    from agentflow.gates import guard_from_spec

    spec = Spec.from_toml(toml)
    return AfBundle(
        spec=spec,
        registry=registry_from_spec(spec),
        guard=guard_from_spec(spec),
    )


def test_toml_roundtrip_via_file(tmp_path):
    bundle = compile_text(DEPLOY_AF)
    path = tmp_path / "deploy.toml"
    path.write_text(bundle.spec.to_toml(), encoding="utf-8")
    restored = load_bundle(str(path))
    report = Harness(
        restored.spec, registry=restored.registry, guard=restored.guard
    ).run_flow("deploy", RunContext())
    assert report.passed


def test_examples_deploy_af_from_disk():
    bundle = compile_file(str(EXAMPLES / "deploy.af"))
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        "deploy", RunContext(), params={"version": "1.4.2"}
    )
    assert report.passed
    assert len(report.outcomes) == 6


def test_examples_deploy_fail_af_from_disk():
    bundle = compile_file(str(EXAMPLES / "deploy_fail.af"))
    report = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True).run_flow(
        "deploy_fail", RunContext()
    )
    assert not report.passed
    failed = [o for o in report.outcomes if o.status == "failed"][0]
    assert failed.action == "set_version"
    assert "gate failed" in (failed.reason or "")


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


def test_unsupported_do_raises():
    with pytest.raises(ValueError, match="unsupported do"):
        compile_text(
            """
            component a {
              responsibility: "x"
              do: fly()
            }
            component b {
              responsibility: "y"
            }
            flow f {
              a -> b
            }
            """,
            source="bad.af",
        )


def test_cli_harness_deploy_af():
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentflow",
            "harness",
            str(EXAMPLES / "deploy.af"),
            "--param",
            "version=1.4.2",
            "--no-persist",
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert proc.returncode == 0
    assert "passed" in proc.stdout
    assert "failed" not in proc.stdout.split(":")[0]


def test_cli_harness_deploy_fail_af():
    proc = subprocess.run(
        [sys.executable, "-m", "agentflow", "harness", str(EXAMPLES / "deploy_fail.af")],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert proc.returncode == 2
    assert "failed" in proc.stdout.lower()


def test_cli_harness_toml_roundtrip(tmp_path):
    bundle = compile_file(str(EXAMPLES / "deploy.af"))
    path = tmp_path / "deploy.toml"
    path.write_text(bundle.spec.to_toml(), encoding="utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentflow",
            "harness",
            str(path),
            "--param",
            "version=1.4.2",
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "6 passed" in proc.stdout or "passed" in proc.stdout
