"""Parser for the AgentFlow language (``.af`` files).

AgentFlow is a small language for describing verified action graphs: named
``component``s (with optional ``do`` implementations and ``gate`` predicates) and
``flow``s (ordered pipelines). Programs compile to :class:`~agentflow.schema.Spec`
plus a :class:`~agentflow.registry.ProcessRegistry` of real process functions.

Syntax (v0) is intentionally minimal — blocks with ``key: value`` lines and
``flow`` bodies written as ``a -> b -> c``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_BLOCK_START = re.compile(r"^(component|flow)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{\s*$")
_BLOCK_END = re.compile(r"^\}\s*$")
_FLOW_ARROW = re.compile(r"\s*->\s*")
_KEY_VALUE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$")


@dataclass
class AfComponent:
    name: str
    responsibility: str = ""
    depends_on: list[str] = field(default_factory=list)
    verify: list[str] = field(default_factory=list)
    gates: list[str] = field(default_factory=list)
    do: str | None = None  # e.g. shell("true"), set(version = "1.4.2")
    source_line: int = 0


@dataclass
class AfFlow:
    name: str
    stages: list[str] = field(default_factory=list)
    source_line: int = 0


@dataclass
class AfProgram:
    components: dict[str, AfComponent] = field(default_factory=dict)
    flows: list[AfFlow] = field(default_factory=list)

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


def _split_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _parse_stages(line: str) -> list[str]:
    return [s.strip() for s in _FLOW_ARROW.split(line.strip()) if s.strip()]


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value


def parse_text(text: str, *, source: str = "") -> AfProgram:
    program = AfProgram()
    block_kind: str | None = None
    block_name: str | None = None
    block_start = 0
    current_comp: AfComponent | None = None
    current_flow: AfFlow | None = None

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        start = _BLOCK_START.match(line)
        if start:
            if block_kind is not None:
                raise ValueError(f"{source}:{lineno}: nested block not allowed")
            block_kind, block_name = start.group(1), start.group(2)
            block_start = lineno
            if block_kind == "component":
                if block_name in program.components:
                    raise ValueError(f"{source}:{lineno}: duplicate component {block_name!r}")
                current_comp = AfComponent(name=block_name, source_line=lineno)
            else:
                current_flow = AfFlow(name=block_name, source_line=lineno)
            continue

        if _BLOCK_END.match(line):
            if block_kind is None:
                raise ValueError(f"{source}:{lineno}: unexpected '}}'")
            if block_kind == "component" and current_comp is not None:
                program.components[current_comp.name] = current_comp
            elif block_kind == "flow" and current_flow is not None:
                if not current_flow.stages:
                    raise ValueError(
                        f"{source}:{block_start}: flow {block_name!r} has no stages "
                        "(use: a -> b -> c)"
                    )
                program.add_flow(current_flow)
            block_kind = block_name = None
            current_comp = current_flow = None
            continue

        if block_kind is None:
            raise ValueError(f"{source}:{lineno}: expected component/flow block, got {line!r}")

        if block_kind == "flow":
            if current_flow is None:
                raise ValueError(f"{source}:{lineno}: internal error (no flow)")
            if "->" in line:
                stages = _parse_stages(line)
                if len(stages) < 2:
                    raise ValueError(f"{source}:{lineno}: flow needs at least two stages")
                current_flow.stages = stages
            else:
                kv = _KEY_VALUE.match(line)
                if kv and kv.group(1) == "stages":
                    stages = _parse_stages(kv.group(2))
                    if len(stages) < 2:
                        raise ValueError(f"{source}:{lineno}: flow needs at least two stages")
                    current_flow.stages = stages
                else:
                    raise ValueError(f"{source}:{lineno}: flow body must be 'a -> b -> c'")
            continue

        # component body
        if current_comp is None:
            raise ValueError(f"{source}:{lineno}: internal error (no component)")
        if _BLOCK_START.match(line):
            raise ValueError(f"{source}:{lineno}: nested block not allowed")
        kv = _KEY_VALUE.match(line)
        if not kv:
            raise ValueError(f"{source}:{lineno}: expected key: value, got {line!r}")
        key, value = kv.group(1), kv.group(2).strip()
        if key == "responsibility":
            current_comp.responsibility = _strip_quotes(value)
        elif key == "depends_on":
            current_comp.depends_on = _split_list(value)
        elif key == "verify":
            current_comp.verify.append(_strip_quotes(value))
        elif key == "do":
            current_comp.do = value
        elif key == "gate":
            current_comp.gates.append(value.strip())
        else:
            raise ValueError(f"{source}:{lineno}: unknown component field {key!r}")

    if block_kind is not None:
        raise ValueError(f"{source}: unclosed {block_kind} {block_name!r}")
    return program


def parse_file(path: str) -> AfProgram:
    with open(path, "r", encoding="utf-8") as handle:
        program = parse_text(handle.read(), source=path)
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))
    return program
