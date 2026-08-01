from agentflow.agent import DagPlanner, FlowPlanner, HarnessAgent, LLMPlanner, toolbox
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.scaffold import generate_registry
from agentflow.schema import Component, Flow, Spec


def _spec():
    spec = Spec()
    for name in ("SCAN", "ANALYZE", "REPORT", "DEPLOY", "TEST"):
        spec.add_component(Component(name=name))
    spec.add_flow(Flow(name="security_scan", stages=["SCAN", "ANALYZE", "REPORT"]))
    spec.add_flow(Flow(name="deploy_pipeline", stages=["DEPLOY", "TEST"]))
    return spec


def test_toolbox_has_a_tool_per_action():
    tools = toolbox(_spec())
    names = {t.name for t in tools}
    assert {"SCAN", "ANALYZE", "REPORT", "DEPLOY", "TEST"} <= names


def test_flow_planner_picks_matching_flow():
    spec = _spec()
    plan = FlowPlanner().plan("run a security scan", spec, generate_registry(spec))
    assert plan == ["SCAN", "ANALYZE", "REPORT"]


def test_agent_achieves_goal_via_flow_plan():
    spec = _spec()
    harness = Harness(spec)
    agent = HarnessAgent(harness, planner=FlowPlanner())
    report = agent.achieve("deploy pipeline")
    assert report.plan == ["DEPLOY", "TEST"]
    assert report.achieved
    assert [o.status for o in report.outcomes] == ["passed", "passed"]


def test_dag_planner_orders_components():
    spec = Spec()
    for name in ("A_ONE", "B_TWO"):
        spec.add_component(Component(name=name))
    spec.components["B_TWO"].depends_on.append("A_ONE")
    plan = DagPlanner().plan("anything", spec, generate_registry(spec))
    assert plan.index("A_ONE") < plan.index("B_TWO")


def test_llm_planner_validates_and_falls_back():
    spec = _spec()
    registry = generate_registry(spec)

    # A model that returns valid + bogus action names.
    def good_complete(prompt):
        return "SCAN\nNOT_A_REAL_ACTION\nANALYZE\n"

    plan = LLMPlanner(good_complete).plan("scan", spec, registry)
    assert plan == ["SCAN", "ANALYZE"]  # bogus name dropped

    # A model that errors -> planner falls back to FlowPlanner.
    def boom_complete(prompt):
        raise RuntimeError("no backend")

    fallback = LLMPlanner(boom_complete).plan("security scan", spec, registry)
    assert fallback == ["SCAN", "ANALYZE", "REPORT"]


def test_agent_replans_after_failure():
    spec = _spec()

    # Make ANALYZE always fail so the agent must stop/replan.
    from agentflow.context import ProcessResult
    registry = generate_registry(spec)

    def failing_analyze(ctx):
        return ProcessResult(action="ANALYZE", ok=False, error="nope")

    registry.register("ANALYZE", failing_analyze, override=True)
    harness = Harness(spec, registry=registry, max_attempts=1)
    agent = HarnessAgent(harness, planner=FlowPlanner(), max_replans=1)
    report = agent.achieve("security scan")
    assert not report.achieved
    assert report.replans == 1
    assert any(o.status == "failed" for o in report.outcomes)
