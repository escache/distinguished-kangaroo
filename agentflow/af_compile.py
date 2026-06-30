"""Compile AgentFlow programs to Spec + ProcessRegistry + runtime guard."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .af_parser import AfComponent, AfProgram, parse_file, parse_text
from .gates import guard_from_spec, make_guard
from .harness import Guard
from .registry import ProcessFn, ProcessRegistry
from .runbook import Step
from .schema import Component, Flow, Spec
from .steptypes import build_check, build_noop, build_set, build_shell

_SHELL_RE = re.compile(r"""^shell\s*\(\s*(?:"([^"]*)"|'([^']*)'|cmd\s*=\s*"([^"]*)")\s*\)\s*$""")
_SET_RE = re.compile(
    r"""^set\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^)]+))\s*\)\s*$"""
)
_NOOP_RE = re.compile(r"^noop\s*\(\s*\)\s*$")
_CHECK_RE = re.compile(
    r"""^check\s*\(\s*([A-Za-z_][A-Za-z0-9_.]+)\s*(==|!=|<=|>=|<|>)\s*(?:"([^"]*)"|'([^']*)'|([^)]+))\s*\)\s*$"""
)
_GATE_TO_CHECK_OP = {"==": "equals", "!=": "not_equals", "<": "lt", ">": "gt", "<=": "le", ">=": "ge"}


@dataclass
class AfBundle:
    """A compiled AgentFlow program ready for the harness."""

    spec: Spec
    registry: ProcessRegistry
    guard: Guard | None
    source: str = ""

    @classmethod
    def load(cls, path: str) -> "AfBundle":
        return compile_program(parse_file(path), source=path)


def _kind_for(comp: AfComponent) -> str:
    do = (comp.do or "").strip()
    if do.startswith("shell"):
        return "shell"
    if do.startswith("set"):
        return "set"
    if do.startswith("check"):
        return "check"
    if do.startswith("noop") or not do:
        return "noop" if do else "gate"
    return "noop"


def _literal_from_groups(groups: tuple) -> str:
    for g in groups:
        if g is not None:
            return g.strip().strip('"').strip("'")
    return ""


def _coerce_check_value(value: str):
    if value == "true":
        return True
    if value == "false":
        return False
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value


def _build_do(comp: AfComponent) -> ProcessFn:
    """Build the process function for a component's ``do`` (gates are separate)."""
    do = (comp.do or "").strip()
    if not do:
        # Gate-only components still run a noop; the harness guard enforces gates.
        step = Step(id=comp.name, type="noop")
        return build_noop(step)

    shell = _SHELL_RE.match(do)
    if shell:
        cmd = shell.group(1) or shell.group(2) or shell.group(3)
        step = Step(id=comp.name, type="shell", params={"cmd": cmd})
        return build_shell(step)

    set_match = _SET_RE.match(do)
    if set_match:
        key = set_match.group(1)
        value = _literal_from_groups(set_match.groups()[1:])
        step = Step(
            id=comp.name,
            type="set",
            params={"key": key, "value": value},
        )
        return build_set(step)

    if _NOOP_RE.match(do):
        step = Step(id=comp.name, type="noop")
        return build_noop(step)

    check = _CHECK_RE.match(do)
    if check:
        ref = check.group(1)
        op = _GATE_TO_CHECK_OP.get(check.group(2), "equals")
        value = _literal_from_groups(check.groups()[2:])
        step = Step(
            id=comp.name,
            type="check",
            params={"ref": ref, "op": op, "value": _coerce_check_value(value)},
        )
        return build_check(step)

    raise ValueError(f"component {comp.name!r}: unsupported do: {do!r}")


def compile_program(program: AfProgram, *, source: str = "") -> AfBundle:
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))

    spec = Spec()
    registry = ProcessRegistry()

    for comp in program.components.values():
        spec.add_component(
            Component(
                name=comp.name,
                kind=_kind_for(comp),
                responsibility=comp.responsibility or comp.name,
                depends_on=list(comp.depends_on),
                verify=list(comp.verify),
                gates=list(comp.gates),
                source_lines=[comp.source_line] if comp.source_line else [],
            )
        )
        registry.register(comp.name, _build_do(comp))

    for flow in program.flows:
        spec.add_flow(Flow(name=flow.name, stages=list(flow.stages), source_line=flow.source_line))

    return AfBundle(
        spec=spec,
        registry=registry,
        guard=guard_from_spec(spec),
        source=source,
    )


def compile_file(path: str) -> AfBundle:
    return compile_program(parse_file(path), source=path)


def compile_text(text: str, *, source: str = "") -> AfBundle:
    program = parse_text(text, source=source)
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))
    return compile_program(program, source=source)
