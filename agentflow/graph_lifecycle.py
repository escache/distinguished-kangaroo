"""Node lifecycle state machine — execution is stateful, not fire-and-forget."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable


class NodeLifecycleState(str, Enum):
    CREATED = "created"
    REGISTERED = "registered"
    VALIDATED = "validated"
    AUTHORIZED = "authorized"
    ALLOCATED = "allocated"
    READY = "ready"
    EXECUTING = "executing"
    CHECKPOINT = "checkpoint"
    VERIFYING = "verifying"
    CONSENSUS = "consensus"
    COMPLETED = "completed"
    SEALED = "sealed"
    ARCHIVED = "archived"
    FAILED = "failed"
    RECOVERY = "recovery"
    ROLLBACK = "rollback"
    RETRY = "retry"
    REVERIFY = "reverify"


# Happy path transitions
HAPPY_PATH: tuple[NodeLifecycleState, ...] = (
    NodeLifecycleState.CREATED,
    NodeLifecycleState.REGISTERED,
    NodeLifecycleState.VALIDATED,
    NodeLifecycleState.AUTHORIZED,
    NodeLifecycleState.ALLOCATED,
    NodeLifecycleState.READY,
    NodeLifecycleState.EXECUTING,
    NodeLifecycleState.CHECKPOINT,
    NodeLifecycleState.VERIFYING,
    NodeLifecycleState.CONSENSUS,
    NodeLifecycleState.COMPLETED,
    NodeLifecycleState.SEALED,
    NodeLifecycleState.ARCHIVED,
)

# Failure / recovery path
RECOVERY_PATH: tuple[NodeLifecycleState, ...] = (
    NodeLifecycleState.FAILED,
    NodeLifecycleState.RECOVERY,
    NodeLifecycleState.ROLLBACK,
    NodeLifecycleState.RETRY,
    NodeLifecycleState.REVERIFY,
)

# Map relay pipeline stages → lifecycle states during verification
RELAY_TO_LIFECYCLE: dict[str, NodeLifecycleState] = {
    "precondition": NodeLifecycleState.VALIDATED,
    "dependency": NodeLifecycleState.VALIDATED,
    "structural": NodeLifecycleState.VALIDATED,
    "semantic": NodeLifecycleState.AUTHORIZED,
    "security": NodeLifecycleState.AUTHORIZED,
    "execute": NodeLifecycleState.EXECUTING,
    "output": NodeLifecycleState.CHECKPOINT,
    "execution_verify": NodeLifecycleState.VERIFYING,
    "runtime": NodeLifecycleState.VERIFYING,
    "consensus": NodeLifecycleState.CONSENSUS,
    "audit": NodeLifecycleState.SEALED,
    "state_update": NodeLifecycleState.COMPLETED,
    "seal": NodeLifecycleState.SEALED,
}


@dataclass
class NodeLifecycleRecord:
    node_id: str
    state: NodeLifecycleState = NodeLifecycleState.CREATED
    history: list[tuple[NodeLifecycleState, str]] = field(default_factory=list)

    def transition(self, new_state: NodeLifecycleState, detail: str = "") -> None:
        self.history.append((self.state, detail))
        self.state = new_state


class NodeLifecycleTracker:
    """Track lifecycle state per node; emit transitions to tracer callback."""

    def __init__(self, on_transition: Callable[[str, NodeLifecycleState, str], None] | None = None) -> None:
        self._nodes: dict[str, NodeLifecycleRecord] = {}
        self._on_transition = on_transition

    def register(self, node_id: str) -> NodeLifecycleRecord:
        rec = NodeLifecycleRecord(node_id=node_id)
        rec.transition(NodeLifecycleState.REGISTERED, "registered in execution graph")
        self._nodes[node_id] = rec
        self._emit(node_id, NodeLifecycleState.REGISTERED, "registered")
        return rec

    def get(self, node_id: str) -> NodeLifecycleRecord | None:
        return self._nodes.get(node_id)

    def advance(self, node_id: str, state: NodeLifecycleState, detail: str = "") -> None:
        rec = self._nodes.setdefault(node_id, NodeLifecycleRecord(node_id=node_id))
        rec.transition(state, detail)
        self._emit(node_id, state, detail)

    def on_relay_stage(self, node_id: str, stage: str, passed: bool) -> None:
        if not passed:
            self.advance(node_id, NodeLifecycleState.FAILED, f"relay {stage} failed")
            return
        mapped = RELAY_TO_LIFECYCLE.get(stage)
        if mapped:
            self.advance(node_id, mapped, stage)

    def on_execute_start(self, node_id: str) -> None:
        self.advance(node_id, NodeLifecycleState.EXECUTING, "execute")

    def on_execute_done(self, node_id: str, passed: bool) -> None:
        if passed:
            self.advance(node_id, NodeLifecycleState.COMPLETED, "execute passed")
            self.advance(node_id, NodeLifecycleState.SEALED, "audit sealed")
            self.advance(node_id, NodeLifecycleState.ARCHIVED, "archived")
        else:
            self.advance(node_id, NodeLifecycleState.FAILED, "execute failed")
            self.advance(node_id, NodeLifecycleState.RECOVERY, "recovery started")

    def snapshot(self) -> dict[str, str]:
        return {nid: rec.state.value for nid, rec in self._nodes.items()}

    def _emit(self, node_id: str, state: NodeLifecycleState, detail: str) -> None:
        if self._on_transition:
            self._on_transition(node_id, state, detail)
