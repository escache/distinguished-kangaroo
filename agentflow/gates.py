"""Harness guards built from per-component gate expressions."""

from __future__ import annotations

from .af_gates import evaluate_gate, evaluate_gates
from .context import ProcessResult, RunContext
from .harness import Guard
from .schema import Component, Spec

_GATE_VERIFY_PREFIX = "gate:"


def gates_for_component(comp: Component) -> list[str]:
    """Return all runtime gate expressions declared on a component."""
    seen: set[str] = set()
    out: list[str] = []
    for expr in comp.gates:
        expr = expr.strip()
        if expr and expr not in seen:
            seen.add(expr)
            out.append(expr)
    for line in comp.verify:
        if line.strip().lower().startswith(_GATE_VERIFY_PREFIX):
            expr = line.split(":", 1)[1].strip()
            if expr and expr not in seen:
                seen.add(expr)
                out.append(expr)
    return out


def gate_line_for(comp: Component, expr: str) -> int | None:
    for item in comp.gate_lines:
        if item.get("expr") == expr and item.get("line"):
            return int(item["line"])
    return comp.source_lines[0] if comp.source_lines else None


def gates_by_action(spec: Spec) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for name, comp in spec.components.items():
        gates = gates_for_component(comp)
        if gates:
            mapping[name] = gates
    return mapping


def make_guard(gates: dict[str, list[str]], spec: Spec | None = None) -> Guard | None:
    if not gates:
        return None

    def guard(action: str, result: ProcessResult, ctx: RunContext) -> tuple[bool, str]:
        exprs = gates.get(action)
        if not exprs:
            return True, ""
        comp = spec.components.get(action) if spec else None
        for expr in exprs:
            ok, msg = evaluate_gate(expr, action, result, ctx)
            if not ok:
                if comp:
                    line = gate_line_for(comp, expr)
                    if line:
                        msg = f"{msg} (.af:{line})"
                return False, msg
        return True, ""

    return guard


def guard_from_spec(spec: Spec) -> Guard | None:
    return make_guard(gates_by_action(spec), spec=spec)
