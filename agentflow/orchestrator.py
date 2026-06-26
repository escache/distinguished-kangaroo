"""Self-verifying orchestration over a :class:`Spec`.

This is the "agentic" core. Given a flow (an ordered list of stages), the
orchestrator:

    for each stage:
        1. ask the agent to implement the component
        2. run the verifier (the gate)
        3. if it fails, feed the critique back and retry (up to max_attempts)
        4. stop the flow early if a stage can't be made to pass (configurable)

The verify-gate-between-steps pattern is the thing that makes agent pipelines
trustworthy: no stage's output is accepted until it clears its own contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .agents import Agent, AgentResult, NodeTask, Verifier, VerifyOutcome
from .analysis import CycleError, topological_order
from .schema import Component, Flow, Spec


@dataclass
class StageReport:
    component_name: str
    passed: bool
    attempts: int
    result: AgentResult | None
    outcome: VerifyOutcome | None
    skipped_reason: str = ""

    @property
    def status(self) -> str:
        if self.skipped_reason:
            return "skipped"
        return "passed" if self.passed else "failed"


@dataclass
class FlowRunReport:
    flow_name: str
    stages: list[StageReport] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(s.passed for s in self.stages if not s.skipped_reason)

    @property
    def summary(self) -> str:
        counts = {"passed": 0, "failed": 0, "skipped": 0}
        for stage in self.stages:
            counts[stage.status] += 1
        return (
            f"{self.flow_name}: {counts['passed']} passed, "
            f"{counts['failed']} failed, {counts['skipped']} skipped"
        )


class Orchestrator:
    """Drives agents over spec flows with verification gates and retries."""

    def __init__(
        self,
        spec: Spec,
        agent: Agent,
        verifier: Verifier | None = None,
        max_attempts: int = 3,
        stop_on_failure: bool = True,
    ) -> None:
        self.spec = spec
        self.agent = agent
        self.verifier = verifier or Verifier()
        self.max_attempts = max(1, max_attempts)
        self.stop_on_failure = stop_on_failure

    def _component_for(self, stage: str) -> Component:
        return self.spec.components.get(stage) or Component(name=stage)

    def run_component(self, stage: str) -> StageReport:
        """Run a single component through the build/verify retry loop."""
        component = self._component_for(stage)
        critique = ""
        last_result: AgentResult | None = None
        last_outcome: VerifyOutcome | None = None

        for attempt in range(1, self.max_attempts + 1):
            task = NodeTask(component=component, attempt=attempt, critique=critique)
            last_result = self.agent.run(task)
            last_outcome = self.verifier.verify(component, last_result)
            if last_outcome.passed:
                return StageReport(stage, True, attempt, last_result, last_outcome)
            critique = last_outcome.notes

        return StageReport(stage, False, self.max_attempts, last_result, last_outcome)

    def run_flow(self, flow: Flow) -> FlowRunReport:
        report = FlowRunReport(flow_name=flow.name)
        halted = False
        for stage in flow.stages:
            if halted:
                report.stages.append(
                    StageReport(stage, False, 0, None, None, skipped_reason="upstream stage failed")
                )
                continue
            stage_report = self.run_component(stage)
            report.stages.append(stage_report)
            if not stage_report.passed and self.stop_on_failure:
                halted = True
        return report

    def run_flow_by_name(self, name: str) -> FlowRunReport:
        for flow in self.spec.flows:
            if flow.name == name:
                return self.run_flow(flow)
        raise KeyError(f"no flow named {name!r}")

    def run_all(self) -> list[FlowRunReport]:
        return [self.run_flow(flow) for flow in self.spec.flows]

    def run_dag(self) -> "DagRunReport":
        """Build every component once, in dependency (topological) order.

        Unlike :meth:`run_flow`, this respects the *whole* dependency graph: a
        component is only attempted after all of its ``depends_on`` have passed.
        If an upstream dependency failed, the component is skipped (so failures
        propagate exactly along the edges that matter).

        Raises:
            CycleError: if the dependency graph is cyclic and therefore has no
                valid build order. Inspect ``CycleError.cycles`` or lint first.
        """
        order = topological_order(self.spec)  # raises CycleError on cycles
        report = DagRunReport(order=order)
        passed: set[str] = set()

        for name in order:
            component = self._component_for(name)
            blocked = [
                dep
                for dep in component.depends_on
                if dep in self.spec.components and dep not in passed
            ]
            if blocked:
                report.stages.append(
                    StageReport(
                        name,
                        False,
                        0,
                        None,
                        None,
                        skipped_reason=f"blocked by failed upstream: {', '.join(sorted(blocked))}",
                    )
                )
                continue
            stage_report = self.run_component(name)
            report.stages.append(stage_report)
            if stage_report.passed:
                passed.add(name)
        return report


@dataclass
class DagRunReport:
    order: list[str] = field(default_factory=list)
    stages: list[StageReport] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(s.passed for s in self.stages if not s.skipped_reason)

    @property
    def summary(self) -> str:
        counts = {"passed": 0, "failed": 0, "skipped": 0}
        for stage in self.stages:
            counts[stage.status] += 1
        return (
            f"DAG ({len(self.stages)} components): {counts['passed']} passed, "
            f"{counts['failed']} failed, {counts['skipped']} skipped"
        )
