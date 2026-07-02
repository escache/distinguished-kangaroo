"""The runtime harness: execute process functions over flows and the DAG.

Where :class:`~agentflow.orchestrator.Orchestrator` is design-time (agents
*generate code* for components), the :class:`Harness` is run-time: it *executes*
the registered process functions, threading a shared :class:`RunContext`, applying
an optional guard (postcondition check) after each action, retrying on failure,
and recording everything to a :class:`Tracer`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable

from .analysis import topological_order
from .context import ProcessResult, RunContext
from .policy import PolicyDecision, PolicyDocument, evaluate_pre_action
from .registry import ProcessRegistry
from .scaffold import generate_registry
from .schema import Flow, Spec
from .tracing import Tracer

# A guard validates a result against runtime expectations.
Guard = Callable[[str, ProcessResult, RunContext], "tuple[bool, str]"]


@dataclass
class ActionOutcome:
    action: str
    status: str  # "passed" | "failed" | "skipped"
    attempts: int
    result: ProcessResult | None = None
    reason: str = ""


@dataclass
class HarnessReport:
    name: str
    outcomes: list[ActionOutcome] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        if self.pending:
            return False
        return (
            all(o.status == "passed" for o in self.outcomes if o.status not in ("skipped", "pending"))
            and any(o.status == "passed" for o in self.outcomes)
        )

    @property
    def pending(self) -> bool:
        return any(o.status == "pending" for o in self.outcomes)

    @property
    def summary(self) -> str:
        counts = {"passed": 0, "failed": 0, "skipped": 0}
        for outcome in self.outcomes:
            counts[outcome.status] = counts.get(outcome.status, 0) + 1
        return (
            f"{self.name}: {counts['passed']} passed, "
            f"{counts['failed']} failed, {counts['skipped']} skipped"
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "passed": self.passed,
            "outcomes": [
                {
                    "action": o.action,
                    "status": o.status,
                    "attempts": o.attempts,
                    "reason": o.reason,
                }
                for o in self.outcomes
            ],
        }


class Harness:
    """Executes process functions with guards, retries, and tracing."""

    def __init__(
        self,
        spec: Spec,
        registry: ProcessRegistry | None = None,
        tracer: Tracer | None = None,
        guard: Guard | None = None,
        policy: PolicyDocument | None = None,
        max_attempts: int = 3,
        stop_on_failure: bool = True,
    ) -> None:
        self.spec = spec
        self.registry = registry or generate_registry(spec)
        self.tracer = tracer or Tracer()
        if guard is not None:
            self.guard = guard
        else:
            from .gates import guard_from_spec

            self.guard = guard_from_spec(spec)
        self.policy = policy
        self.max_attempts = max(1, max_attempts)
        self.stop_on_failure = stop_on_failure
        self.policy_decisions: list[tuple[str, PolicyDecision]] = []

    # -- single action ----------------------------------------------------- #
    def run_action(self, action: str, ctx: RunContext) -> ActionOutcome:
        comp = self.spec.components.get(action)

        if comp and comp.approve:
            approvals = ctx.get("_approvals") if isinstance(ctx.get("_approvals"), dict) else {}
            env_ok = os.environ.get("AGENTFLOW_APPROVE") == comp.approve
            if comp.approve not in approvals and not env_ok:
                line = comp.source_lines[0] if comp.source_lines else 0
                loc = f" (.af:{line})" if line else ""
                reason = f"approval required: {comp.approve!r}{loc}"
                self.tracer.emit("approval_required", action, status="pending", detail=reason)
                return ActionOutcome(action, "pending", 0, reason=reason)

        if self.policy is not None and comp and comp.policies:
            if self.policy.environment not in comp.policies:
                reason = (
                    f"policy mismatch: component requires one of {comp.policies!r}, "
                    f"active environment is {self.policy.environment!r}"
                )
                self.tracer.emit("policy_denied", action, status="failed", detail=reason)
                return ActionOutcome(action, "failed", 0, reason=reason)

        if self.policy is not None:
            decision = evaluate_pre_action(action, self.spec, self.policy)
            self.policy_decisions.append((action, decision))
            if not decision.allowed:
                reason = f"policy denied ({decision.rule_id}): {decision.reason}"
                self.tracer.emit("policy_denied", action, status="failed", detail=reason)
                return ActionOutcome(action, "failed", 0, reason=reason)

        if not self.registry.has(action):
            self.tracer.emit("action_missing", action, status="failed")
            return ActionOutcome(action, "failed", 0, reason="no process registered")

        fn = self.registry.get(action)
        last_result: ProcessResult | None = None
        last_reason = ""

        for attempt in range(1, self.max_attempts + 1):
            self.tracer.emit("action_start", action, attempt=attempt)
            try:
                result = fn(ctx)
            except Exception as exc:  # a process must not crash the whole run
                result = ProcessResult(action=action, ok=False, error=f"raised {exc!r}")
            last_result = result

            ok, reason = result.ok, (result.error or "")
            if ok and self.guard is not None:
                ok, guard_msg = self.guard(action, result, ctx)
                if not ok:
                    reason = guard_msg

            if ok:
                ctx.record(result)
                self.tracer.emit("action_pass", action, status="passed", attempt=attempt)
                return ActionOutcome(action, "passed", attempt, result)

            last_reason = reason
            self.tracer.emit(
                "action_fail", action, status="failed", attempt=attempt, detail=reason
            )

        # Record the final failed result for history/visibility.
        if last_result is not None:
            ctx.record(last_result)
        return ActionOutcome(action, "failed", self.max_attempts, last_result, last_reason)

    # -- flow -------------------------------------------------------------- #
    def _apply_flow_params(
        self, flow: Flow, ctx: RunContext, params: dict | None
    ) -> None:
        merged: dict[str, str] = {}
        for item in flow.params:
            if not isinstance(item, dict):
                continue
            name = item.get("name", "")
            default = item.get("default")
            if name and default is not None:
                merged[name] = str(default)
        if params:
            merged.update({k: str(v) for k, v in params.items()})
        for key, value in merged.items():
            ctx.set(key, value)

    def run_flow(
        self,
        flow: Flow | str,
        ctx: RunContext | None = None,
        *,
        params: dict | None = None,
    ) -> HarnessReport:
        flow = self._resolve_flow(flow)
        ctx = ctx if ctx is not None else RunContext()
        self._apply_flow_params(flow, ctx, params)
        report = HarnessReport(name=flow.name)
        self.tracer.emit("flow_start", flow.name, detail=" -> ".join(flow.stages))
        halted = False
        for stage in flow.stages:
            if halted:
                report.outcomes.append(
                    ActionOutcome(stage, "skipped", 0, reason="upstream stage failed")
                )
                self.tracer.emit("action_skip", stage, status="skipped")
                continue
            outcome = self.run_action(stage, ctx)
            report.outcomes.append(outcome)
            if outcome.status in ("failed", "pending") and self.stop_on_failure:
                halted = True
        self.tracer.emit("flow_end", flow.name, status="passed" if report.passed else "failed")
        return report

    # -- whole dependency DAG --------------------------------------------- #
    def run_dag(self, ctx: RunContext | None = None) -> HarnessReport:
        order = topological_order(self.spec)  # raises CycleError on cycles
        ctx = ctx if ctx is not None else RunContext()
        report = HarnessReport(name="dag")
        self.tracer.emit("dag_start", detail=f"{len(order)} components")
        passed: set[str] = set()
        for name in order:
            comp = self.spec.components.get(name)
            blocked = [
                d
                for d in (comp.depends_on if comp else [])
                if d in self.spec.components and d not in passed
            ]
            if blocked:
                report.outcomes.append(
                    ActionOutcome(
                        name, "skipped", 0, reason=f"blocked by: {', '.join(sorted(blocked))}"
                    )
                )
                self.tracer.emit("action_skip", name, status="skipped")
                continue
            outcome = self.run_action(name, ctx)
            report.outcomes.append(outcome)
            if outcome.status == "passed":
                passed.add(name)
        self.tracer.emit("dag_end", status="passed" if report.passed else "failed")
        return report

    def _resolve_flow(self, flow: Flow | str) -> Flow:
        if isinstance(flow, Flow):
            return flow
        for candidate in self.spec.flows:
            if candidate.name == flow:
                return candidate
        raise KeyError(f"no flow named {flow!r}")
