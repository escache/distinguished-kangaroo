from agentflow.context import ProcessResult, RunContext
from agentflow.harness import Harness
from agentflow.registry import ProcessRegistry
from agentflow.schema import Component, Flow, Spec


def _spec():
    spec = Spec()
    for name in ("A_ONE", "B_TWO", "C_THREE"):
        spec.add_component(Component(name=name))
    spec.components["B_TWO"].depends_on.append("A_ONE")
    spec.components["C_THREE"].depends_on.append("B_TWO")
    spec.add_flow(Flow(name="flow_001", stages=["A_ONE", "B_TWO", "C_THREE"]))
    return spec


def test_harness_runs_flow_and_records_context():
    spec = _spec()
    harness = Harness(spec)
    ctx = RunContext()
    report = harness.run_flow("flow_001", ctx)
    assert report.passed
    assert ctx.completed == {"A_ONE", "B_TWO", "C_THREE"}
    assert [o.status for o in report.outcomes] == ["passed", "passed", "passed"]


def test_harness_dag_respects_dependency_order():
    spec = _spec()
    harness = Harness(spec)
    report = harness.run_dag()
    names = [o.action for o in report.outcomes]
    assert names.index("A_ONE") < names.index("B_TWO") < names.index("C_THREE")
    assert report.passed


def test_guard_failure_triggers_retry_then_fail():
    spec = _spec()
    calls = {"A_ONE": 0}

    def guard(action, result, ctx):
        if action == "A_ONE":
            calls["A_ONE"] += 1
            return False, "guard always rejects A_ONE"
        return True, ""

    harness = Harness(spec, guard=guard, max_attempts=2)
    report = harness.run_flow("flow_001", RunContext())
    assert not report.passed
    assert calls["A_ONE"] == 2  # retried up to the limit
    statuses = {o.action: o.status for o in report.outcomes}
    assert statuses["A_ONE"] == "failed"
    assert statuses["B_TWO"] == "skipped"


def test_process_exception_is_contained():
    spec = Spec()
    spec.add_component(Component(name="BOOM_ONE"))
    spec.add_component(Component(name="OK_TWO"))
    spec.add_flow(Flow(name="f", stages=["BOOM_ONE", "OK_TWO"]))

    registry = ProcessRegistry()

    def boom(ctx):
        raise RuntimeError("kaboom")

    def ok(ctx):
        return ProcessResult(action="OK_TWO", ok=True)

    registry.register("BOOM_ONE", boom)
    registry.register("OK_TWO", ok)

    harness = Harness(spec, registry=registry, max_attempts=1)
    report = harness.run_flow("f", RunContext())
    statuses = {o.action: o.status for o in report.outcomes}
    assert statuses["BOOM_ONE"] == "failed"  # exception did not crash the run
    assert statuses["OK_TWO"] == "skipped"


def test_tracer_records_timeline():
    spec = _spec()
    harness = Harness(spec)
    harness.run_flow("flow_001", RunContext())
    kinds = [e.kind for e in harness.tracer.events]
    assert "flow_start" in kinds
    assert kinds.count("action_pass") == 3
    assert "flow_end" in kinds
