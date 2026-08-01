"""Tests for spec-level gate guards."""

from __future__ import annotations

from agentflow.context import ProcessResult, RunContext
from agentflow.gates import guard_from_spec, make_guard
from agentflow.harness import Harness
from agentflow.schema import Component, Flow, Spec


def _mini_spec() -> Spec:
    spec = Spec()
    spec.add_component(
        Component(name="write", kind="set", gates=["exists payload"])
    )
    spec.add_component(
        Component(name="check_it", kind="gate", depends_on=["write"], gates=["payload == ok"])
    )
    spec.add_flow(Flow(name="main", stages=["write", "check_it"]))
    return spec


def test_make_guard_enforces_all_declared_components():
    spec = _mini_spec()
    guard = guard_from_spec(spec)
    assert guard is not None

    ctx = RunContext()
    ok, _ = guard("write", ProcessResult("write", ok=True, output={}), ctx)
    assert not ok

    ctx.set("payload", "ok")
    ok, _ = guard("write", ProcessResult("write", ok=True, output={}), ctx)
    assert ok

    ok, _ = guard("check_it", ProcessResult("check_it", ok=True, output={}), ctx)
    assert ok


def test_make_guard_ignores_ungated_actions():
    guard = make_guard({"only": ["exists x"]})
    assert guard is not None
    ok, _ = guard("other", ProcessResult("other", ok=True), RunContext())
    assert ok


def test_harness_applies_spec_gates_automatically():
    spec = _mini_spec()
    registry = _mini_spec_registry()
    harness = Harness(spec, registry=registry)
    ctx = RunContext()
    ctx.set("payload", "ok")
    report = harness.run_flow("main", ctx)
    assert report.passed


def test_harness_gate_failure_stops_flow():
    spec = Spec()
    spec.add_component(
        Component(name="write", kind="set", gates=["exists never_set"])
    )
    spec.add_component(
        Component(name="check_it", kind="gate", depends_on=["write"], gates=["payload == ok"])
    )
    spec.add_flow(Flow(name="main", stages=["write", "check_it"]))
    registry = _mini_spec_registry()
    harness = Harness(spec, registry=registry, stop_on_failure=True)
    report = harness.run_flow("main", RunContext())
    assert not report.passed
    assert report.outcomes[0].status == "failed"
    assert report.outcomes[1].status == "skipped"


def test_harness_gate_failure_reason():
    spec = Spec()
    spec.add_component(
        Component(
            name="pin",
            kind="set",
            impl='set(version = "1.0")',
            gates=['version == "2.0"'],
        )
    )
    spec.add_component(Component(name="done", kind="noop", impl="noop()"))
    spec.add_flow(Flow(name="f", stages=["pin", "done"]))

    from agentflow.af_compile import registry_from_spec

    harness = Harness(spec, registry=registry_from_spec(spec), stop_on_failure=True)
    report = harness.run_flow("f", RunContext())
    assert not report.passed
    assert "gate failed" in (report.outcomes[0].reason or "")


def _mini_spec_registry():
    from agentflow.registry import ProcessRegistry
    from agentflow.runbook import Step
    from agentflow.steptypes import build_noop, build_set

    reg = ProcessRegistry()
    reg.register("write", build_set(Step(id="write", type="set", params={"key": "payload", "value": "ok"})))
    reg.register("check_it", build_noop(Step(id="check_it", type="noop")))
    return reg
