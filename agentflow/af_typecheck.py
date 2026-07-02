"""Compile-time type checking for AgentFlow gate expressions."""

from __future__ import annotations

import re

from .af_ast import AfProgram, GateExpr
from .af_gates import _COMPARE_RE, _CONTAINS_RE, _EXISTS_RE
from .af_schema import ContextEnv, env_for_action, infer_struct_fields, _kind_for
from .af_typecheck_errors import TypecheckError

_CURRENT_FIELDS = frozenset({"exit", "stdout", "stderr", "duration_s", "noop", "ok"})


def _parse_gate_refs(expr: str) -> list[tuple[str, str | None]]:
    expr = expr.strip()
    exists = _EXISTS_RE.match(expr)
    if exists:
        return [_split_ref(exists.group("ref"))]
    contains = _CONTAINS_RE.match(expr)
    if contains:
        return [_split_ref(contains.group("ref"))]
    match = _COMPARE_RE.match(expr)
    if match:
        return [_split_ref(match.group("ref"))]
    return []


def _split_ref(ref: str) -> tuple[str, str | None]:
    if "." not in ref:
        return ref, None
    root, field = ref.split(".", 1)
    return root, field


def _current_fields(action: str, program: AfProgram) -> frozenset[str]:
    comp = program.components.get(action)
    if not comp:
        return _CURRENT_FIELDS
    fields = infer_struct_fields(comp)
    if fields:
        return fields | frozenset({"ok"})
    kind = _kind_for(comp)
    if kind == "shell":
        return _CURRENT_FIELDS
    if kind in ("noop", "gate"):
        return frozenset({"noop", "ok"})
    return frozenset({"ok"})


def _check_ref(
    root: str,
    field: str | None,
    *,
    action: str,
    env: ContextEnv,
    program: AfProgram,
) -> str | None:
    # Current-step shorthand: exit, stdout, ok, or action.field
    if field is None and root in _CURRENT_FIELDS:
        allowed = _current_fields(action, program)
        if root in allowed:
            return None
        return f"field {root!r} not produced by step {action!r}"

    if root == action:
        allowed = _current_fields(action, program)
        if field is None:
            return None
        if field in allowed:
            return None
        allowed_s = ", ".join(sorted(allowed)) or "(none)"
        return f"unknown field {root}.{field!r} (step produces: {allowed_s})"

    if field is None:
        if root in env.scalars:
            return None
        if root in env.structs:
            return None
        known = sorted(env.scalars | set(env.structs))
        return f"unknown ref {root!r} (in scope: {', '.join(known) or 'none'})"

    if root in env.structs:
        allowed = env.structs[root]
        if field in allowed:
            return None
        allowed_s = ", ".join(sorted(allowed)) or "(none)"
        return f"unknown field {root}.{field!r} (available: {allowed_s})"

    if root in program.components:
        return f"unknown field {root}.{field!r} (component {root!r} has no produces: fields)"

    if root in env.scalars:
        return f"ref {root!r} is a scalar; cannot access .{field}"

    known = sorted(env.scalars | set(env.structs))
    return f"unknown ref {root!r} (in scope: {', '.join(known) or 'none'})"


def _check_gate_expr(
    gate: GateExpr,
    *,
    action: str,
    env: ContextEnv,
    program: AfProgram,
) -> list[TypecheckError]:
    expr = gate.expr.strip()
    if not expr:
        return []
    if not (_EXISTS_RE.match(expr) or _CONTAINS_RE.match(expr) or _COMPARE_RE.match(expr)):
        return [TypecheckError(f"invalid gate syntax {expr!r}", gate.span.format(program.source))]

    errors: list[TypecheckError] = []
    for root, field in _parse_gate_refs(expr):
        msg = _check_ref(root, field, action=action, env=env, program=program)
        if msg:
            errors.append(TypecheckError(msg, gate.span.format(program.source)))
    return errors


def typecheck_program(program: AfProgram, *, flow_name: str | None = None) -> list[TypecheckError]:
    errors: list[TypecheckError] = []
    flows = program.flows
    if flow_name:
        flows = [f for f in flows if f.name == flow_name]
    elif flows:
        flows = [flows[0]]

    for flow in flows:
        seen: set[str] = set()
        for stage in flow.stages:
            comp = program.components.get(stage)
            if not comp:
                continue
            for dep in comp.depends_on:
                if dep not in seen:
                    errors.append(
                        TypecheckError(
                            f"stage {stage!r} runs before dependency {dep!r}",
                            comp.span.format(program.source),
                        )
                    )
            env = env_for_action(program, flow, stage)
            for gate in comp.gates:
                errors.extend(_check_gate_expr(gate, action=stage, env=env, program=program))
            seen.add(stage)
    return errors


def assert_typecheck(program: AfProgram, *, flow_name: str | None = None) -> None:
    errors = typecheck_program(program, flow_name=flow_name)
    if errors:
        raise ValueError("typecheck failed: " + "; ".join(str(e) for e in errors))
