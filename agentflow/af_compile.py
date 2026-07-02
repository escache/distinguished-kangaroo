"""Compile AgentFlow programs to Spec + ProcessRegistry + runtime guard."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .af_ast import AfProgram
from .af_parser import parse_file as _parse_af_file, parse_text
from .af_typecheck import assert_typecheck
from .gates import guard_from_spec
from .harness import Guard
from .registry import ProcessFn, ProcessRegistry
from .runbook import Step
from .scaffold import generate_registry
from .schema import Component, Flow, Spec
from .steptypes import build_check, build_noop, build_set, build_shell

_SHELL_RE = re.compile(r"""^shell\s*\(\s*(?:"([^"]*)"|'([^']*)'|cmd\s*=\s*"([^"]*)")\s*\)\s*$""")
_LIFE_RE = re.compile(r"""^life\s*\(\s*(?:"([^"]*)"|'([^']*)'|([A-Za-z_][A-Za-z0-9_]*))\s*\)\s*$""")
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


def _kind_for(comp) -> str:
    do = (comp.do or "").strip()
    if do.startswith("life"):
        return "life"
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


def _build_do(comp) -> ProcessFn:
    """Build the process function for a component's ``do`` (gates are separate)."""
    return build_process_fn(comp.name, comp.do)


def build_process_fn(name: str, do: str | None) -> ProcessFn:
    """Build a process function from a ``do`` implementation string."""
    do = (do or "").strip()
    if not do:
        step = Step(id=name, type="noop")
        return build_noop(step)

    shell = _SHELL_RE.match(do)
    if shell:
        cmd = shell.group(1) or shell.group(2) or shell.group(3)
        step = Step(id=name, type="shell", params={"cmd": cmd})
        return build_shell(step)

    life = _LIFE_RE.match(do)
    if life:
        adapter = life.group(1) or life.group(2) or life.group(3)
        from .life_adapters import build_life_adapter

        return build_life_adapter(adapter)

    set_match = _SET_RE.match(do)
    if set_match:
        key = set_match.group(1)
        value = _literal_from_groups(set_match.groups()[1:])
        step = Step(
            id=name,
            type="set",
            params={"key": key, "value": value},
        )
        return build_set(step)

    if _NOOP_RE.match(do):
        step = Step(id=name, type="noop")
        return build_noop(step)

    check = _CHECK_RE.match(do)
    if check:
        ref = check.group(1)
        op = _GATE_TO_CHECK_OP.get(check.group(2), "equals")
        value = _literal_from_groups(check.groups()[2:])
        step = Step(
            id=name,
            type="check",
            params={"ref": ref, "op": op, "value": _coerce_check_value(value)},
        )
        return build_check(step)

    raise ValueError(f"component {name!r}: unsupported do: {do!r}")


def registry_from_spec(spec: Spec) -> ProcessRegistry:
    """Rebuild a process registry from compiled ``impl`` fields on the spec."""
    if not any(comp.impl.strip() for comp in spec.components.values()):
        return generate_registry(spec)
    registry = ProcessRegistry()
    for name, comp in spec.components.items():
        registry.register(name, build_process_fn(name, comp.impl or None))
    return registry


def compile_program(program: AfProgram, *, source: str = "", flow_name: str | None = None) -> AfBundle:
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))

    program.source = source or program.source
    assert_typecheck(program, flow_name=flow_name)

    spec = Spec()
    registry = ProcessRegistry()

    for comp in program.components.values():
        gate_exprs = comp.gate_exprs
        spec.add_component(
            Component(
                name=comp.name,
                kind=_kind_for(comp),
                responsibility=comp.responsibility or comp.name,
                depends_on=list(comp.depends_on),
                verify=list(comp.verify),
                gates=gate_exprs,
                gate_lines=[
                    {"expr": g.expr, "line": g.span.line} for g in comp.gates
                ],
                impl=(comp.do or "").strip(),
                produces=list(comp.produces),
                policies=list(comp.policies),
                approve=comp.approve,
                relay=comp.relay,
                section=comp.section,
                source_lines=[comp.span.line] if comp.span.line else [],
            )
        )
        registry.register(comp.name, _build_do(comp))

    for flow in program.flows:
        spec.add_flow(
            Flow(
                name=flow.name,
                stages=list(flow.stages),
                params=[{
                    "name": p.name,
                    "type": p.type_name,
                    **({"default": p.default_value} if p.default_value is not None else {}),
                } for p in flow.params],
                source_line=flow.span.line,
            )
        )

    return AfBundle(
        spec=spec,
        registry=registry,
        guard=guard_from_spec(spec),
        source=source,
    )


def compile_file(path: str, *, flow_name: str | None = None) -> AfBundle:
    program = _parse_af_file(path)
    return compile_program(program, source=path, flow_name=flow_name)


def compile_text(text: str, *, source: str = "", flow_name: str | None = None) -> AfBundle:
    program = parse_text(text, source=source)
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))
    return compile_program(program, source=source, flow_name=flow_name)
