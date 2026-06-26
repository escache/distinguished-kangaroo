from agentflow.agents import AgentResult, EchoAgent, NodeTask, Verifier
from agentflow.analysis import CycleError
from agentflow.orchestrator import Orchestrator
from agentflow.schema import Component, Flow, Spec


def _spec_with_flow(stages):
    spec = Spec()
    for name in stages:
        spec.add_component(
            Component(
                name=name,
                kind="generic",
                verify=[f"`{name}` exists and exposes a documented, typed interface."],
            )
        )
    spec.add_flow(Flow(name="flow_001", stages=stages))
    return spec


def test_echo_agent_passes_default_verifier():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO"])
    orch = Orchestrator(spec, agent=EchoAgent())
    report = orch.run_flow_by_name("flow_001")
    assert report.passed
    assert [s.status for s in report.stages] == ["passed", "passed"]
    assert all(s.attempts == 1 for s in report.stages)


class _AlwaysEmptyAgent:
    name = "empty"

    def run(self, task: NodeTask) -> AgentResult:
        return AgentResult(component_name=task.component.name, artifact="")


def test_failing_stage_halts_and_skips_downstream():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO", "GAMMA_THREE"])
    orch = Orchestrator(spec, agent=_AlwaysEmptyAgent(), max_attempts=2)
    report = orch.run_flow_by_name("flow_001")
    assert not report.passed
    assert report.stages[0].status == "failed"
    assert report.stages[0].attempts == 2  # retried up to the limit
    assert report.stages[1].status == "skipped"
    assert report.stages[2].status == "skipped"


def test_keep_going_runs_all_stages_even_on_failure():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO"])
    orch = Orchestrator(
        spec, agent=_AlwaysEmptyAgent(), max_attempts=1, stop_on_failure=False
    )
    report = orch.run_flow_by_name("flow_001")
    assert [s.status for s in report.stages] == ["failed", "failed"]


class _FlakyAgent:
    """Fails the first attempt, then succeeds once it sees the critique."""

    name = "flaky"

    def run(self, task: NodeTask) -> AgentResult:
        if task.attempt == 1:
            return AgentResult(component_name=task.component.name, artifact="")
        return AgentResult(
            component_name=task.component.name,
            artifact="def impl(x):\n    if x is None:\n        raise ValueError('x')\n    return x\n",
        )


def test_retry_recovers_after_critique():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO"])
    orch = Orchestrator(spec, agent=_FlakyAgent(), max_attempts=3)
    report = orch.run_flow_by_name("flow_001")
    assert report.passed
    assert report.stages[0].attempts == 2


def test_custom_verifier_check_is_enforced():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO"])

    def must_mention_logging(component, result):
        ok = "log" in result.artifact.lower()
        return ok, "artifact must reference logging"

    verifier = Verifier(custom_checks=[must_mention_logging])
    orch = Orchestrator(spec, agent=EchoAgent(), verifier=verifier, max_attempts=1)
    report = orch.run_flow_by_name("flow_001")
    # EchoAgent output does not mention logging, so the custom gate fails.
    assert not report.passed
    assert "logging" in report.stages[0].outcome.notes


def _dag_spec():
    spec = Spec()
    for name in ("A_ONE", "B_TWO", "C_THREE"):
        spec.add_component(
            Component(
                name=name,
                verify=[f"`{name}` exists and exposes a documented, typed interface."],
            )
        )
    # A -> B -> C dependency chain.
    spec.components["B_TWO"].depends_on.append("A_ONE")
    spec.components["C_THREE"].depends_on.append("B_TWO")
    return spec


def test_dag_runs_in_dependency_order():
    spec = _dag_spec()
    orch = Orchestrator(spec, agent=EchoAgent())
    report = orch.run_dag()
    assert report.passed
    names = [s.component_name for s in report.stages]
    assert names.index("A_ONE") < names.index("B_TWO") < names.index("C_THREE")


def test_dag_skips_components_blocked_by_failed_upstream():
    spec = _dag_spec()
    orch = Orchestrator(spec, agent=_AlwaysEmptyAgent(), max_attempts=1)
    report = orch.run_dag()
    statuses = {s.component_name: s.status for s in report.stages}
    assert statuses["A_ONE"] == "failed"
    assert statuses["B_TWO"] == "skipped"
    assert statuses["C_THREE"] == "skipped"


def test_dag_raises_on_cycle():
    spec = _dag_spec()
    spec.components["A_ONE"].depends_on.append("C_THREE")  # introduce a cycle
    orch = Orchestrator(spec, agent=EchoAgent())
    try:
        orch.run_dag()
    except CycleError:
        return
    raise AssertionError("expected CycleError")


def test_unknown_flow_raises():
    spec = _spec_with_flow(["ALPHA_ONE", "BETA_TWO"])
    orch = Orchestrator(spec, agent=EchoAgent())
    try:
        orch.run_flow_by_name("nope")
    except KeyError:
        return
    raise AssertionError("expected KeyError for unknown flow")
