"""Executable specification schema — knowledge graph for verifiable execution.

Trees and arrow diagrams become typed nodes, edges, policies, and verification
relays that the runtime can execute, not merely document.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# Standard verification relay pipeline (applied to every node unless overridden).
DEFAULT_RELAY_STAGES: tuple[str, ...] = (
    "structural",
    "dependency",
    "policy",
    "execution",
    "output",
    "audit",
    "state",
    "signature",
    "consensus",
)

RELAY_STAGES_BEFORE_EXECUTE: tuple[str, ...] = ("structural", "dependency", "policy")
RELAY_STAGES_AFTER_EXECUTE: tuple[str, ...] = (
    "execution",
    "output",
    "audit",
    "state",
    "signature",
    "consensus",
)


@dataclass
class AuditSpec:
    hash: bool = True
    timestamp: bool = True
    signature: bool = False

    @classmethod
    def from_dict(cls, data: Any) -> "AuditSpec":
        if not isinstance(data, dict):
            return cls()
        return cls(
            hash=bool(data.get("hash", True)),
            timestamp=bool(data.get("timestamp", True)),
            signature=bool(data.get("signature", False)),
        )


@dataclass
class OnFailureSpec:
    retry: int = 3
    rollback: str = ""
    escalate: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "OnFailureSpec":
        if not isinstance(data, dict):
            return cls()
        return cls(
            retry=int(data.get("retry", 3)),
            rollback=str(data.get("rollback", "")),
            escalate=str(data.get("escalate", "")),
        )


@dataclass
class Policy:
    """Named executable condition set (checks become runtime gates)."""

    name: str
    conditions: list[str] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_dict(cls, name: str, data: Any) -> "Policy":
        if isinstance(data, str):
            return cls(name=name, description=data)
        if not isinstance(data, dict):
            return cls(name=name)
        cond = data.get("condition") or data.get("conditions") or []
        if isinstance(cond, str):
            cond = [cond]
        return cls(
            name=name,
            conditions=[str(c) for c in cond],
            description=str(data.get("description", data.get("name", ""))),
        )


@dataclass
class ConsensusSpec:
    """Balance semantics — quorum or compound conditions."""

    name: str = ""
    require_verifiers: int = 0
    total_verifiers: int = 0
    conditions: list[str] = field(default_factory=list)
    operator: str = "AND"  # AND | OR

    @classmethod
    def from_dict(cls, data: Any) -> "ConsensusSpec | None":
        if not data:
            return None
        if not isinstance(data, dict):
            return None
        cond = data.get("conditions") or data.get("require") or []
        if isinstance(cond, str):
            cond = [cond]
        rv = data.get("requires") or data.get("require_verifiers")
        tv = data.get("total_verifiers") or data.get("of")
        if isinstance(rv, str) and " of " in rv:
            parts = rv.replace("verifiers", "").strip().split(" of ")
            if len(parts) == 2:
                rv, tv = int(parts[0]), int(parts[1])
        return cls(
            name=str(data.get("name", "")),
            require_verifiers=int(rv or 0),
            total_verifiers=int(tv or 0),
            conditions=[str(c) for c in cond],
            operator=str(data.get("operator", "AND")).upper(),
        )


@dataclass
class TypedEdge:
    """Semantic dependency — every arrow has meaning."""

    from_node: str
    to_node: str
    relation: str  # e.g. provides_key, provides_buffer

    @classmethod
    def from_dict(cls, data: Any) -> "TypedEdge":
        if not isinstance(data, dict):
            raise ValueError("edge must be a mapping")
        return cls(
            from_node=str(data.get("from") or data.get("from_node") or ""),
            to_node=str(data.get("to") or data.get("to_node") or ""),
            relation=str(data.get("relation") or data.get("type") or "depends_on"),
        )


@dataclass
class ExecutionNode:
    """One node in the knowledge graph — executable, not documentary."""

    id: str
    category: str = ""
    phase: str = ""
    requires: list[str] = field(default_factory=list)
    requires_policies: list[str] = field(default_factory=list)
    executes: list[str] = field(default_factory=list)
    verifies: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    on_failure: OnFailureSpec = field(default_factory=OnFailureSpec)
    audit: AuditSpec = field(default_factory=AuditSpec)
    timeout_seconds: float = 300.0
    consensus: ConsensusSpec | None = None
    state_transitions: dict[str, str] = field(default_factory=dict)
    metrics: list[str] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "ExecutionNode":
        if not isinstance(data, dict):
            raise ValueError("node must be a mapping")
        proc = data.get("process") if isinstance(data.get("process"), dict) else data
        node_id = str(
            data.get("id")
            or data.get("name")
            or (proc.get("id") if isinstance(proc, dict) else "")
            or ""
        )
        if not node_id:
            raise ValueError("node requires id")
        requires = proc.get("requires") if isinstance(proc, dict) else data.get("requires")
        if requires is None:
            requires = data.get("depends_on", [])
        if isinstance(requires, str):
            requires = [requires]
        executes = proc.get("executes") if isinstance(proc, dict) else data.get("executes", [])
        verifies = proc.get("verifies") if isinstance(proc, dict) else data.get("verifies", [])
        outputs = proc.get("outputs") if isinstance(proc, dict) else data.get("outputs", [])
        policies = proc.get("requires_policies") if isinstance(proc, dict) else data.get(
            "requires_policies", data.get("policies", [])
        )
        for key in (executes, verifies, outputs, policies):
            if isinstance(key, str):
                raise ValueError(f"{node_id}: list fields must be arrays")
        on_fail = proc.get("on_failure") if isinstance(proc, dict) else data.get("on_failure")
        audit = proc.get("audit") if isinstance(proc, dict) else data.get("audit")
        return cls(
            id=node_id,
            category=str(data.get("category", "")),
            phase=str(data.get("phase") or (proc.get("phase") if isinstance(proc, dict) else "")),
            requires=[str(r) for r in (requires or [])],
            requires_policies=[str(p) for p in (policies or [])],
            executes=[str(e) for e in (executes or [])],
            verifies=[str(v) for v in (verifies or [])],
            outputs=[str(o) for o in (outputs or [])],
            on_failure=OnFailureSpec.from_dict(on_fail),
            audit=AuditSpec.from_dict(audit),
            timeout_seconds=float(data.get("timeout_seconds", data.get("timeout", 300))),
            consensus=ConsensusSpec.from_dict(data.get("consensus") or data.get("balance")),
            state_transitions={
                str(k): str(v)
                for k, v in (data.get("state_transitions") or {}).items()
            },
            metrics=[str(m) for m in (data.get("metrics") or [])],
            description=str(data.get("description", data.get("responsibility", ""))),
        )


@dataclass
class VerificationRelaySpec:
    stages: list[str] = field(default_factory=lambda: list(DEFAULT_RELAY_STAGES))

    @classmethod
    def from_dict(cls, data: Any) -> "VerificationRelaySpec":
        if not data:
            return cls()
        if isinstance(data, list):
            return cls(stages=[str(s) for s in data])
        if isinstance(data, dict):
            stages = data.get("stages") or data.get("pipeline") or list(DEFAULT_RELAY_STAGES)
            return cls(stages=[str(s) for s in stages])
        return cls()


@dataclass
class ExecutionGraph:
    """Full executable specification — nodes, typed edges, policies, execution order."""

    title: str = ""
    nodes: dict[str, ExecutionNode] = field(default_factory=dict)
    edges: list[TypedEdge] = field(default_factory=list)
    policies: dict[str, Policy] = field(default_factory=dict)
    verification_relay: VerificationRelaySpec = field(default_factory=VerificationRelaySpec)
    execution_flow: list[str] = field(default_factory=list)
    modules: dict[str, list[str]] = field(default_factory=dict)

    def add_node(self, node: ExecutionNode) -> None:
        self.nodes[node.id] = node

    def add_edge(self, edge: TypedEdge) -> None:
        self.edges.append(edge)

    def ordered_nodes(self) -> list[str]:
        """Resolve execution order from execution_flow or typed-edge topological sort."""
        if self.execution_flow:
            return [n for n in self.execution_flow if n in self.nodes]
        return _topological_from_edges(self.nodes, self.edges)


def _topological_from_edges(
    nodes: dict[str, ExecutionNode], edges: list[TypedEdge]
) -> list[str]:
    deps: dict[str, set[str]] = {n: set() for n in nodes}
    for edge in edges:
        if edge.to_node in deps and edge.from_node in nodes:
            deps[edge.to_node].add(edge.from_node)
    for node in nodes.values():
        for req in node.requires:
            if req in deps:
                deps[node.id].add(req)
    order: list[str] = []
    ready = {n for n, d in deps.items() if not d}
    while ready:
        n = sorted(ready)[0]
        ready.remove(n)
        order.append(n)
        for other, d in deps.items():
            if n in d:
                d.remove(n)
                if not d:
                    ready.add(other)
    if len(order) != len(nodes):
        remaining = [n for n in nodes if n not in order]
        order.extend(sorted(remaining))
    return order
