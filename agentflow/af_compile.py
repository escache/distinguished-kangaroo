"""Compile AgentFlow programs to Spec + ProcessRegistry + runtime guard."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .af_gates import evaluate_gate
from .af_parser import AfComponent, AfProgram, parse_file, parse_text
from .context import ProcessResult, RunContext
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


def _kind_for(do: str | None) -> str:
    if not do:
        return "gate"
    if do.startswith("shell"):
        return "shell"
    if do.startswith("set"):
        return "set"
    if do.startswith("check"):
        return "check"
    return "noop"


def _literal_from_groups(groups: tuple) -> str:
    for g in groups:
        if g is not None:
            return g.strip().strip('"').strip("'")
    return ""


def _build_do(comp: AfComponent) -> ProcessFn:
    do = (comp.do or "").strip()
    if not do:
        if comp.gate:
            return _build_gate_as_check(comp)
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


def _build_gate_as_check(comp: AfComponent) -> ProcessFn:
    gate = (comp.gate or "").strip()
    match = re.match(
        r"^([A-Za-z_][A-Za-z0-9_.]*)\s*(==|!=|<=|>=|<|>)\s*(.+)$",
        gate,
    )
    if not match:
        raise ValueError(f"component {comp.name!r}: cannot compile gate {gate!r}")
    ref = match.group(1)
    op = _GATE_TO_CHECK_OP.get(match.group(2), "equals")
    value = _coerce_check_value(match.group(3).strip().strip('"').strip("'"))
    step = Step(
        id=comp.name,
        type="check",
        params={"ref": ref, "op": op, "value": value},
    )
    return build_check(step)


def _make_guard(components: dict[str, AfComponent]) -> Guard | None:
    gates = {name: comp.gate for name, comp in components.items() if comp.gate and comp.do}
    if not gates:
        return None

    def guard(action: str, result: ProcessResult, ctx: RunContext) -> tuple[bool, str]:
        expr = gates.get(action)
        if not expr:
            return True, ""
        return evaluate_gate(expr, action, result, ctx)

    return guard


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
                kind=_kind_for(comp.do),
                responsibility=comp.responsibility or comp.name,
                depends_on=list(comp.depends_on),
                verify=list(comp.verify)
                or ([f"gate: {comp.gate}"] if comp.gate else []),
                source_lines=[comp.source_line] if comp.source_line else [],
            )
        )
        registry.register(comp.name, _build_do(comp))

    for flow in program.flows:
        spec.add_flow(Flow(name=flow.name, stages=list(flow.stages), source_line=flow.source_line))

    return AfBundle(
        spec=spec,
        registry=registry,
        guard=_make_guard(program.components),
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
