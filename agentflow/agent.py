"""The agentic layer: plan a goal into actions, then drive the harness.

Each process function is exposed as a :class:`Tool`. A :class:`Planner` turns a
natural-language goal plus the available tools into an ordered list of actions;
the :class:`HarnessAgent` then executes that plan through the harness (with the
same guards/retries/tracing) and can re-plan if a step fails.

Planners provided:
- :class:`FlowPlanner` -- pick the spec flow whose name/stages best match the goal.
- :class:`DagPlanner` -- topologically order the whole dependency graph.
- :class:`LLMPlanner` -- ask a model (any ``complete(prompt) -> str`` callable),
  validate its choices against the registry, and fall back to :class:`FlowPlanner`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Protocol

from .analysis import CycleError, topological_order
from .context import RunContext
from .harness import ActionOutcome, Harness
from .policy import PolicyDocument, evaluate_pre_action, filter_plan
from .registry import ProcessRegistry
from .scaffold import build_catalog
from .schema import Spec
from .tracing import Tracer


@dataclass
class Tool:
    """An agent-callable wrapper around one process function."""

    name: str
    description: str
    aliases: list[str] = field(default_factory=list)

    def run(self, harness: Harness, ctx: RunContext) -> ActionOutcome:
        return harness.run_action(self.name, ctx)


def toolbox(spec: Spec) -> list[Tool]:
    """Build a Tool per catalog action, with descriptions for an LLM to read."""
    tools: list[Tool] = []
    for entry in build_catalog(spec):
        desc = entry.responsibility or entry.name
        if entry.depends_on:
            desc += f" (depends on: {', '.join(entry.depends_on)})"
        tools.append(Tool(name=entry.name, description=desc, aliases=entry.aliases))
    return tools


class Planner(Protocol):
    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]: ...


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t}


class FlowPlanner:
    """Choose the flow whose name/stages overlap the goal the most."""

    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]:
        if not spec.flows:
            return []
        goal_tokens = _tokens(goal)
        best = spec.flows[0]
        best_score = -1
        for flow in spec.flows:
            haystack = _tokens(flow.name + " " + " ".join(flow.stages))
            score = len(goal_tokens & haystack)
            if score > best_score:
                best, best_score = flow, score
        return list(best.stages)


class DagPlanner:
    """Plan = topological order of all components (raises on cycles)."""

    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]:
        return topological_order(spec)


class LLMPlanner:
    """Plan via a model; validate against the registry; fall back to flows."""

    def __init__(self, complete: Callable[[str], str], max_actions: int = 25) -> None:
        self._complete = complete
        self._fallback = FlowPlanner()
        self._max_actions = max_actions

    def _prompt(self, goal: str, tools: list[Tool]) -> str:
        listed = "\n".join(f"- {t.name}: {t.description}" for t in tools[:200])
        return (
            f"Goal: {goal}\n\n"
            "Available actions (use exact names):\n"
            f"{listed}\n\n"
            "Return an ordered plan, one action name per line, no commentary."
        )

    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]:
        tools = toolbox(spec)
        try:
            raw = self._complete(self._prompt(goal, tools))
        except Exception:
            return self._fallback.plan(goal, spec, registry)
        chosen: list[str] = []
        for line in raw.splitlines():
            token = line.strip().lstrip("-*0123456789. ").strip()
            if token and registry.has(token) and registry.canonical(token) not in chosen:
                chosen.append(registry.canonical(token))
            if len(chosen) >= self._max_actions:
                break
        return chosen or self._fallback.plan(goal, spec, registry)


class PolicyBlockedError(ValueError):
    """Raised when policy blocks every action in a plan."""


class PolicyAwarePlanner:
    """Wrap a planner and drop actions that violate the active policy."""

    def __init__(self, inner: Planner, policy: PolicyDocument | None) -> None:
        self._inner = inner
        self._policy = policy

    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]:
        raw = self._inner.plan(goal, spec, registry)
        allowed, denials = filter_plan(raw, spec, self._policy)
        if denials and not allowed:
            reasons = "; ".join(d.reason for d in denials[:3])
            raise PolicyBlockedError(f"policy blocked all planned actions: {reasons}")
        return allowed


@dataclass
class AgentRunReport:
    goal: str
    plan: list[str] = field(default_factory=list)
    outcomes: list[ActionOutcome] = field(default_factory=list)
    replans: int = 0

    @property
    def achieved(self) -> bool:
        return bool(self.outcomes) and all(
            o.status == "passed" for o in self.outcomes if o.status != "skipped"
        )

    @property
    def summary(self) -> str:
        counts = {"passed": 0, "failed": 0, "skipped": 0}
        for outcome in self.outcomes:
            counts[outcome.status] = counts.get(outcome.status, 0) + 1
        verdict = "ACHIEVED" if self.achieved else "INCOMPLETE"
        return (
            f"goal {verdict}: {counts['passed']} passed, {counts['failed']} failed, "
            f"{counts['skipped']} skipped (replans={self.replans})"
        )


class HarnessAgent:
    """Plans a goal into actions and executes them through the harness."""

    def __init__(
        self,
        harness: Harness,
        planner: Planner | None = None,
        max_replans: int = 1,
    ) -> None:
        self.harness = harness
        self.planner = planner or FlowPlanner()
        self.max_replans = max_replans
        self.tracer: Tracer = harness.tracer

    def achieve(self, goal: str, ctx: RunContext | None = None) -> AgentRunReport:
        ctx = ctx if ctx is not None else RunContext()
        try:
            plan = self.planner.plan(goal, self.harness.spec, self.harness.registry)
        except CycleError as exc:
            self.tracer.emit("plan_failed", detail=str(exc))
            return AgentRunReport(goal=goal, plan=[], outcomes=[])

        report = AgentRunReport(goal=goal, plan=list(plan))
        self.tracer.emit("plan", detail=" -> ".join(plan) or "(empty)")

        remaining = list(plan)
        replans = 0
        while remaining:
            action = remaining.pop(0)
            outcome = self.harness.run_action(action, ctx)
            report.outcomes.append(outcome)
            if outcome.status == "failed":
                if replans < self.max_replans:
                    replans += 1
                    report.replans = replans
                    self.tracer.emit("replan", detail=f"after failed {action}")
                    # Re-plan and continue with any *new* actions not yet attempted.
                    try:
                        newplan = self.planner.plan(
                            goal, self.harness.spec, self.harness.registry
                        )
                    except CycleError:
                        newplan = []
                    attempted = {o.action for o in report.outcomes}
                    remaining = [a for a in newplan if a not in attempted]
                    continue
                break
        return report
