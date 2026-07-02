"""Formal AST for the AgentFlow language (``.af``)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SourceSpan:
    line: int
    col: int = 0

    def format(self, source: str = "") -> str:
        prefix = f"{source}:" if source else ""
        return f"{prefix}{self.line}:{self.col}" if self.col else f"{prefix}{self.line}"


@dataclass
class GateExpr:
    expr: str
    span: SourceSpan = field(default_factory=lambda: SourceSpan(0))


@dataclass
class FlowParam:
    name: str
    type_name: str = "string"
    default_value: str | None = None
    span: SourceSpan = field(default_factory=lambda: SourceSpan(0))


@dataclass
class AfComponent:
    name: str
    responsibility: str = ""
    depends_on: list[str] = field(default_factory=list)
    verify: list[str] = field(default_factory=list)
    gates: list[GateExpr] = field(default_factory=list)
    produces: list[str] = field(default_factory=list)
    policies: list[str] = field(default_factory=list)
    approve: str = ""
    relay: str = ""  # check | balance | verification | verification_relay
    section: str = ""
    do: str | None = None
    span: SourceSpan = field(default_factory=lambda: SourceSpan(0))

    @property
    def gate_exprs(self) -> list[str]:
        return [g.expr for g in self.gates]


@dataclass
class AfFlow:
    name: str
    stages: list[str] = field(default_factory=list)
    params: list[FlowParam] = field(default_factory=list)
    span: SourceSpan = field(default_factory=lambda: SourceSpan(0))


@dataclass
class AfProgram:
    components: dict[str, AfComponent] = field(default_factory=dict)
    flows: list[AfFlow] = field(default_factory=list)
    source: str = ""

    def add_flow(self, flow: AfFlow) -> None:
        for existing in self.flows:
            if existing.name == flow.name:
                raise ValueError(f"duplicate flow {flow.name!r}")
        self.flows.append(flow)

    def validate(self) -> list[str]:
        problems: list[str] = []
        for name, comp in self.components.items():
            if not comp.responsibility.strip():
                problems.append(f"component {name!r}: responsibility is required")
            for dep in comp.depends_on:
                if dep not in self.components:
                    problems.append(f"component {name!r}: unknown depends_on {dep!r}")
        for flow in self.flows:
            for stage in flow.stages:
                if stage not in self.components:
                    problems.append(f"flow {flow.name!r}: unknown stage {stage!r}")
        return problems
