"""Execute a runbook or harness flow and persist every step.

:class:`RunbookRunner` compiles a runbook, runs each step via the harness (so it
reuses guards/retries/tracing), records each step's status/timing/output/error to
a :class:`~agentflow.runstore.RunStore`, and returns a :class:`RunRecord`.

:class:`HarnessRunner` does the same for harness flows (``.af`` programs, TOML
specs, agent plans) so all autonomous execution lands in one tamper-evident ledger.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .context import RunContext
from .harness import ActionOutcome, Harness, HarnessReport
from .runbook import Runbook
from .runstore import RunStore
from .tracing import Tracer

if TYPE_CHECKING:
    from .policy import PolicyDocument
    from .schema import Flow, Spec


@dataclass
class RunRecord:
    run_id: str
    runbook: str
    status: str
    outcomes: list[ActionOutcome] = field(default_factory=list)
    ctx: RunContext | None = None

    @property
    def passed(self) -> bool:
        return self.status == "passed"

    @property
    def summary(self) -> str:
        counts = {"passed": 0, "failed": 0, "skipped": 0}
        for outcome in self.outcomes:
            counts[outcome.status] = counts.get(outcome.status, 0) + 1
        return (
            f"run {self.run_id} [{self.status}]: {counts['passed']} passed, "
            f"{counts['failed']} failed, {counts['skipped']} skipped"
        )


class RunbookRunner:
    def __init__(
        self,
        store: RunStore | None = None,
        max_attempts: int = 1,
        stop_on_failure: bool = True,
    ) -> None:
        self.store = store or RunStore()
        self.max_attempts = max_attempts
        self.stop_on_failure = stop_on_failure

    def run(self, runbook: Runbook, goal: str = "", ctx: RunContext | None = None) -> RunRecord:
        spec, registry = runbook.compile()
        tracer = Tracer()
        harness = Harness(
            spec,
            registry=registry,
            tracer=tracer,
            max_attempts=self.max_attempts,
            stop_on_failure=self.stop_on_failure,
        )
        ctx = ctx if ctx is not None else RunContext()
        type_by_id = {s.id: s.type for s in runbook.steps}

        run_id = self.store.start_run(runbook.name, goal=goal)
        tracer.emit("run_start", runbook.name, detail=run_id)

        ctx.set("_run", {"id": run_id, "runbook": runbook.name, "goal": goal})
        outcomes: list[ActionOutcome] = []
        halted = False
        for seq, step in enumerate(runbook.steps):
            if halted:
                outcome = ActionOutcome(step.id, "skipped", 0, reason="upstream step failed")
                outcomes.append(outcome)
                self.store.record_step(
                    run_id, seq, step.id, "skipped", type=step.type
                )
                continue

            started = time.time()
            outcome = harness.run_action(step.id, ctx)
            finished = time.time()
            outcomes.append(outcome)

            result = outcome.result
            self.store.record_step(
                run_id,
                seq,
                step.id,
                outcome.status,
                type=type_by_id.get(step.id),
                attempts=outcome.attempts,
                started_at=started,
                finished_at=finished,
                output=result.output if result else None,
                error=(result.error if result else None) or outcome.reason or None,
            )

            if outcome.status == "failed" and self.stop_on_failure and not step.continue_on_error:
                halted = True

        status = "passed" if all(
            o.status == "passed" for o in outcomes if o.status != "skipped"
        ) and any(o.status == "passed" for o in outcomes) else "failed"
        self.store.finish_run(run_id, status)
        tracer.emit("run_end", runbook.name, status=status)

        return RunRecord(run_id=run_id, runbook=runbook.name, status=status, outcomes=outcomes, ctx=ctx)


def _source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class HarnessRunner:
    """Persist harness / ``.af`` / agent flow execution to the audit ledger."""

    def __init__(
        self,
        store: RunStore | None = None,
        max_attempts: int = 3,
        stop_on_failure: bool = True,
        policy: "PolicyDocument | None" = None,
    ) -> None:
        self.store = store or RunStore()
        self.max_attempts = max_attempts
        self.stop_on_failure = stop_on_failure
        self.policy = policy

    def run_flow(
        self,
        harness: Harness,
        flow: "Flow | str",
        *,
        name: str = "",
        goal: str = "",
        run_type: str = "harness",
        source: str = "",
        ctx: RunContext | None = None,
        params: dict | None = None,
    ) -> RunRecord:
        if self.policy is not None:
            harness.policy = self.policy
        ctx = ctx if ctx is not None else RunContext()
        if params:
            for key, value in params.items():
                ctx.set(key, value)
        flow_obj = harness._resolve_flow(flow)
        label = name or flow_obj.name
        run_id = self.store.start_run(
            label,
            goal=goal,
            run_type=run_type,
            source_hash=_source_hash(source) if source else "",
        )
        tracer = harness.tracer
        tracer.emit("run_start", label, detail=run_id)
        ctx.set("_run", {"id": run_id, "runbook": label, "goal": goal, "run_type": run_type})

        outcomes: list[ActionOutcome] = []
        halted = False
        for seq, stage in enumerate(flow_obj.stages):
            if halted:
                outcome = ActionOutcome(stage, "skipped", 0, reason="upstream stage failed")
                outcomes.append(outcome)
                self.store.record_step(run_id, seq, stage, "skipped")
                continue

            started = time.time()
            outcome = harness.run_action(stage, ctx)
            finished = time.time()
            outcomes.append(outcome)

            comp = harness.spec.components.get(stage)
            result = outcome.result
            self.store.record_step(
                run_id,
                seq,
                stage,
                outcome.status,
                type=comp.kind if comp else None,
                attempts=outcome.attempts,
                started_at=started,
                finished_at=finished,
                output=result.output if result else None,
                error=(result.error if result else None) or outcome.reason or None,
            )
            self._record_policy_for_action(run_id, seq, stage, harness)

            if outcome.status == "failed" and self.stop_on_failure:
                halted = True

        status = (
            "passed"
            if all(o.status == "passed" for o in outcomes if o.status != "skipped")
            and any(o.status == "passed" for o in outcomes)
            else "failed"
        )
        self.store.finish_run(run_id, status)
        tracer.emit("run_end", label, status=status)
        return RunRecord(run_id=run_id, runbook=label, status=status, outcomes=outcomes, ctx=ctx)

    def _record_policy_for_action(
        self, run_id: str, seq: int, action: str, harness: Harness
    ) -> None:
        decisions = [d for a, d in harness.policy_decisions if a == action]
        if not decisions:
            return
        decision = decisions[-1]
        self.store.record_policy_decision(
            run_id,
            seq,
            action,
            decision.allowed,
            decision.rule_id,
            decision.reason,
        )

    def run_report(
        self,
        harness: Harness,
        report: HarnessReport,
        *,
        name: str = "",
        goal: str = "",
        run_type: str = "harness",
        source: str = "",
        ctx: RunContext | None = None,
    ) -> RunRecord:
        """Persist an already-executed harness report (e.g. from agent loop)."""
        if self.policy is not None:
            harness.policy = self.policy
        ctx = ctx if ctx is not None else RunContext()
        label = name or report.name
        run_id = self.store.start_run(
            label,
            goal=goal,
            run_type=run_type,
            source_hash=_source_hash(source) if source else "",
        )
        for seq, outcome in enumerate(report.outcomes):
            comp = harness.spec.components.get(outcome.action)
            result = outcome.result
            self.store.record_step(
                run_id,
                seq,
                outcome.action,
                outcome.status,
                type=comp.kind if comp else None,
                attempts=outcome.attempts,
                output=result.output if result else None,
                error=(result.error if result else None) or outcome.reason or None,
            )
            self._record_policy_for_action(run_id, seq, outcome.action, harness)
        status = "passed" if report.passed else "failed"
        self.store.finish_run(run_id, status)
        return RunRecord(run_id=run_id, runbook=label, status=status, outcomes=report.outcomes, ctx=ctx)
