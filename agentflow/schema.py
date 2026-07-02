"""Structured spec model for agentic coding.

The whole point of this package is to convert loose, human-written architecture
notes (hierarchical "tree" docs and arrow-style data-flow mappings) into a
*machine-readable contract* that a coding agent can consume. Agents perform far
better when every component declares its responsibility, its inputs/outputs, its
dependencies, and -- crucially -- how its output should be verified.

These dataclasses are intentionally dependency-free so they can be imported in
any environment (CI, an MCP server, a notebook, a Lambda) without extra installs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Any

from .spec_toml import parse_toml as _parse_spec_toml
from .spec_toml import to_toml_dict


@dataclass
class Component:
    """A single unit of a system with an explicit, agent-readable contract.

    Attributes:
        name: Canonical identifier (e.g. ``BUFFER_VERIFY_SEQUENCE``).
        kind: Coarse category derived from the name (e.g. ``buffer``, ``verify``).
        responsibility: One-line human description of what it does.
        inputs: Components/data this unit consumes.
        outputs: Components/data this unit produces.
        depends_on: Components that must exist/run before this one.
        verify: Concrete checks an agent (or a human) should run to accept the
            implementation of this component. This is the field that turns a
            description into a *testable* contract.
        source_lines: Line numbers in the source document, for traceability.
    """

    name: str
    kind: str = "generic"
    responsibility: str = ""
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    verify: list[str] = field(default_factory=list)
    gates: list[str] = field(default_factory=list)
    gate_lines: list[dict[str, Any]] = field(default_factory=list)
    impl: str = ""  # compiled ``do`` expression (shell/set/check/noop) for TOML round-trip
    produces: list[str] = field(default_factory=list)
    policies: list[str] = field(default_factory=list)
    approve: str = ""
    relay: str = ""
    section: str = ""
    source_lines: list[int] = field(default_factory=list)

    def merge(self, other: "Component") -> None:
        """Fold another observation of the same component into this one."""
        if not self.responsibility and other.responsibility:
            self.responsibility = other.responsibility
        self.inputs = _dedupe(self.inputs + other.inputs)
        self.outputs = _dedupe(self.outputs + other.outputs)
        self.depends_on = _dedupe(self.depends_on + other.depends_on)
        self.verify = _dedupe(self.verify + other.verify)
        self.gates = _dedupe(self.gates + other.gates)
        if not self.impl and other.impl:
            self.impl = other.impl
        self.produces = _dedupe(self.produces + other.produces)
        self.policies = _dedupe(self.policies + other.policies)
        if not self.approve and other.approve:
            self.approve = other.approve
        if not self.relay and other.relay:
            self.relay = other.relay
        if not self.section and other.section:
            self.section = other.section
        self.gate_lines = self.gate_lines + other.gate_lines
        self.source_lines = sorted(set(self.source_lines + other.source_lines))


@dataclass
class Flow:
    """An ordered pipeline of stages, e.g. ``DETECT -> RESPOND -> RECOVER``.

    Flows are the executable backbone: an orchestrator walks ``stages`` in order,
    runs an agent per stage, and inserts a verification gate between stages.
    """

    name: str
    stages: list[str]
    params: list[dict[str, str]] = field(default_factory=list)
    source_line: int = 0

    @property
    def edges(self) -> list[tuple[str, str]]:
        """Adjacent (from, to) pairs implied by the stage ordering."""
        return list(zip(self.stages, self.stages[1:]))


@dataclass
class Spec:
    """A parsed system: named components plus the flows that connect them."""

    components: dict[str, Component] = field(default_factory=dict)
    flows: list[Flow] = field(default_factory=list)

    def add_component(self, component: Component) -> Component:
        existing = self.components.get(component.name)
        if existing:
            existing.merge(component)
            return existing
        self.components[component.name] = component
        return component

    def add_flow(self, flow: Flow) -> None:
        # Skip degenerate or exact-duplicate flows to keep output clean.
        if len(flow.stages) < 2:
            return
        signature = tuple(flow.stages)
        for existing in self.flows:
            if tuple(existing.stages) == signature:
                return
        self.flows.append(flow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "components": {n: asdict(c) for n, c in self.components.items()},
            "flows": [asdict(f) for f in self.flows],
        }

    def to_json(self, indent: int = 2) -> str:
        """Legacy JSON export (not used by harness/agent commands)."""
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)

    def to_toml(self) -> str:
        """Serialize to TOML for harness/agent consumption."""
        return to_toml_dict(self.to_dict())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Spec":
        spec = cls()
        for name, raw in data.get("components", {}).items():
            spec.components[name] = Component(**raw)
        for raw in data.get("flows", []):
            spec.flows.append(Flow(**raw))
        return spec

    @classmethod
    def from_json(cls, text: str) -> "Spec":
        """Legacy JSON loader (not used by harness/agent commands)."""
        return cls.from_dict(json.loads(text))

    @classmethod
    def from_toml(cls, text: str) -> "Spec":
        """Load a spec from TOML (the harness/agent interchange format)."""
        return cls.from_dict(_parse_spec_toml(text))


def _dedupe(items: list[str]) -> list[str]:
    """Order-preserving de-duplication."""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out
