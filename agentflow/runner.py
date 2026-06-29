"""Execute a runbook through the harness and persist every step.

:class:`RunbookRunner` compiles a runbook, runs each step via the harness (so it
reuses guards/retries/tracing), records each step's status/timing/output/error to
a :class:`~agentflow.runstore.RunStore`, and returns a :class:`RunRecord`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .context import RunContext
from .harness import ActionOutcome, Harness
from .runbook import Runbook
from .runstore import RunStore
from .tracing import Tracer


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
