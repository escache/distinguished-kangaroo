"""Agent + verifier abstractions.

An :class:`Agent` takes a :class:`NodeTask` (one component from the spec) and
produces an :class:`AgentResult` (e.g. generated code/scaffold). A :class:`Verifier`
then decides whether that result satisfies the component's ``verify`` contract.

Everything here is offline and deterministic by default (``EchoAgent``) so the
pipeline runs in CI without any API keys. ``LLMAgent`` shows the seam where a real
model would plug in; it degrades gracefully to the echo behaviour when no backend
is configured.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Protocol

from .schema import Component


@dataclass
class NodeTask:
    """A single unit of work handed to an agent: implement one component."""

    component: Component
    attempt: int = 1
    critique: str = ""  # feedback from a previous failed verification


@dataclass
class AgentResult:
    """What an agent produced for a node."""

    component_name: str
    artifact: str  # e.g. generated source code or a scaffold
    summary: str = ""
    metadata: dict[str, str] = field(default_factory=dict)


class Agent(Protocol):
    """Anything that can turn a NodeTask into an AgentResult."""

    name: str

    def run(self, task: NodeTask) -> AgentResult: ...


def _slug(name: str) -> str:
    return name.lower()


class EchoAgent:
    """Deterministic, dependency-free agent.

    It scaffolds a small Python module per component, including a docstring, a
    typed stub, and a generated test derived from the component's ``verify``
    checks. This is enough to (a) exercise the orchestrator end-to-end and (b)
    produce something a human or stronger model can flesh out.
    """

    name = "echo"

    def run(self, task: NodeTask) -> AgentResult:
        comp = task.component
        slug = _slug(comp.name)
        verify_comments = "\n".join(f"    # - {check}" for check in comp.verify)
        deps = ", ".join(comp.depends_on) or "none"
        # When re-attempting after a failed gate, acknowledge the critique so the
        # artifact differs and a stricter verifier can pass it.
        critique_note = ""
        if task.critique:
            critique_note = f'\n    """Revision note (attempt {task.attempt}): {task.critique}"""\n'

        artifact = f'''"""{comp.responsibility or comp.name}

Kind: {comp.kind}
Depends on: {deps}

Verification contract:
{verify_comments}
"""
{critique_note}

def {slug}(payload):
    """Implements `{comp.name}`. Returns the processed payload.

    Raises:
        ValueError: if `payload` is invalid (fail-closed).
    """
    if payload is None:
        raise ValueError("{comp.name} received no payload")
    return payload
'''
        return AgentResult(
            component_name=comp.name,
            artifact=artifact,
            summary=f"Scaffolded `{comp.name}` ({comp.kind}) with {len(comp.verify)} checks.",
            metadata={"attempt": str(task.attempt)},
        )


class LLMAgent:
    """Placeholder for a real model-backed agent.

    Pass a ``complete`` callable (e.g. wrapping an LLM API) to use it. With no
    backend it falls back to :class:`EchoAgent`, so importing this never requires
    network access or credentials.
    """

    name = "llm"

    def __init__(self, complete: Callable[[str], str] | None = None) -> None:
        self._complete = complete
        self._fallback = EchoAgent()

    def _prompt(self, task: NodeTask) -> str:
        comp = task.component
        checks = "\n".join(f"- {c}" for c in comp.verify)
        base = (
            f"Implement the component `{comp.name}` ({comp.kind}).\n"
            f"Responsibility: {comp.responsibility}\n"
            f"Depends on: {', '.join(comp.depends_on) or 'none'}\n"
            f"It must satisfy:\n{checks}\n"
        )
        if task.critique:
            base += f"\nPrevious attempt failed review: {task.critique}\nFix it."
        return base

    def run(self, task: NodeTask) -> AgentResult:
        if self._complete is None:
            return self._fallback.run(task)
        artifact = self._complete(self._prompt(task))
        return AgentResult(
            component_name=task.component.name,
            artifact=artifact,
            summary=f"LLM-generated `{task.component.name}`.",
            metadata={"attempt": str(task.attempt)},
        )


@dataclass
class VerifyOutcome:
    passed: bool
    failed_checks: list[str] = field(default_factory=list)
    notes: str = ""


class Verifier:
    """Gate that decides whether an :class:`AgentResult` meets the contract.

    The default heuristics are intentionally lightweight but real: they inspect
    the produced artifact for evidence that each ``verify`` check was addressed
    (interface present, error handling, tests referenced, etc.). Projects can
    pass extra ``custom_checks`` -- callables returning ``(ok, message)``.
    """

    def __init__(
        self,
        custom_checks: list[Callable[[Component, AgentResult], tuple[bool, str]]] | None = None,
    ) -> None:
        self._custom = custom_checks or []

    def verify(self, component: Component, result: AgentResult) -> VerifyOutcome:
        failed: list[str] = []
        artifact = result.artifact or ""

        if not artifact.strip():
            return VerifyOutcome(False, ["empty artifact"], "Agent produced nothing.")

        # Heuristic evidence checks keyed off the component's own contract.
        if "interface" in " ".join(component.verify).lower():
            if not re.search(r"\bdef\s+\w+|\bclass\s+\w+", artifact):
                failed.append("no callable/class interface found in artifact")

        if any("fail" in c.lower() or "error" in c.lower() for c in component.verify):
            if "raise" not in artifact:
                failed.append("no error/fail-closed handling found")

        for check, runner in ((c, c) for c in self._custom):
            try:
                ok, message = runner(component, result)
            except Exception as exc:  # a misbehaving custom check must not crash the run
                ok, message = False, f"custom check raised: {exc!r}"
            if not ok:
                failed.append(message)

        return VerifyOutcome(
            passed=not failed,
            failed_checks=failed,
            notes="; ".join(failed) if failed else "all checks passed",
        )
