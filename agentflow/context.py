"""Runtime context and process result types for the harness.

The :class:`RunContext` is the shared "blackboard" threaded through every process
function in a run: it holds mutable state, produced artifacts, the set of
completed actions, and an append-only history. Process functions read their
inputs from it and write their outputs back to it, which is what lets a chain of
actions cooperate.

These types live in their own module (with no internal imports) so every other
module can depend on them without creating import cycles.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProcessResult:
    """The outcome of running one process function (one action).

    Attributes:
        action: Canonical action name that produced this result.
        ok: Whether the process succeeded.
        output: Arbitrary payload the process produced (stored for downstream).
        error: Human-readable failure reason when ``ok`` is False.
        logs: Free-form log lines emitted while running.
    """

    action: str
    ok: bool = True
    output: Any = None
    error: str | None = None
    logs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "ok": self.ok,
            "output": self.output,
            "error": self.error,
            "logs": list(self.logs),
        }


@dataclass
class RunContext:
    """Shared, mutable state passed to every process function in a run."""

    state: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, Any] = field(default_factory=dict)
    completed: set[str] = field(default_factory=set)
    history: list[ProcessResult] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)

    def set(self, key: str, value: Any) -> Any:
        self.state[key] = value
        return value

    def get(self, key: str, default: Any = None) -> Any:
        return self.state.get(key, default)

    def has_run(self, action: str) -> bool:
        return action in self.completed

    def log(self, message: str) -> None:
        self.logs.append(message)

    def record(self, result: ProcessResult) -> ProcessResult:
        """Append a result to history and mark the action complete if it passed."""
        self.history.append(result)
        if result.ok:
            self.completed.add(result.action)
        return result

    def snapshot(self) -> dict[str, Any]:
        return {
            "completed": sorted(self.completed),
            "state_keys": sorted(self.state),
            "artifacts": sorted(self.artifacts),
            "history": [r.to_dict() for r in self.history],
        }
