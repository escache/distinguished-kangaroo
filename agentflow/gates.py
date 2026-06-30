"""Harness guards built from per-component gate expressions."""

from __future__ import annotations

from .af_gates import evaluate_gates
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


def gates_by_action(spec: Spec) -> dict[str, list[str]]:
    """Map each component name to its gate expressions."""
    mapping: dict[str, list[str]] = {}
    for name, comp in spec.components.items():
        gates = gates_for_component(comp)
        if gates:
            mapping[name] = gates
    return mapping


def make_guard(gates: dict[str, list[str]]) -> Guard | None:
    """Build a harness guard that enforces all gates (AND semantics per action)."""
    if not gates:
        return None

    def guard(action: str, result: ProcessResult, ctx: RunContext) -> tuple[bool, str]:
        exprs = gates.get(action)
        if not exprs:
            return True, ""
        return evaluate_gates(exprs, action, result, ctx)

    return guard


def guard_from_spec(spec: Spec) -> Guard | None:
    """Build a guard from gate expressions stored on the spec's components."""
    return make_guard(gates_by_action(spec))
