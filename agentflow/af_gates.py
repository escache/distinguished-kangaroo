"""Runtime gate expressions for AgentFlow programs.

A ``gate`` is a postcondition checked after each action runs. Expressions are
deliberately small so they are easy for humans and agents to emit reliably.
"""

from __future__ import annotations

import re
from typing import Any

from .context import ProcessResult, RunContext
from .steptypes import resolve_ref

_GATE_RE = re.compile(
    r"^"
    r"(?P<ref>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)"
    r"\s*(?P<op>==|!=|<=|>=|<|>)"
    r"\s*"
    r"(?P<expected>.+)"
    r"$"
)

_OPS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    ">": lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
}


def _parse_literal(text: str) -> Any:
    text = text.strip()
    if text == "true":
        return True
    if text == "false":
        return False
    if text == "null":
        return None
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    try:
        if "." in text:
            return float(text)
        return int(text)
    except ValueError:
        return text


def _resolve_gate_ref(ref: str, action: str, result: ProcessResult, ctx: RunContext) -> Any:
    """Resolve a gate reference against the current result and context."""
    if ref == "exit" and isinstance(result.output, dict):
        return result.output.get("exit")
    if ref == "ok":
        return result.ok
    if "." not in ref:
        # Bare name: prefer context state (prior step), else current output field.
        from_ctx = resolve_ref(ctx, ref)
        if from_ctx is not None:
            return from_ctx
        if isinstance(result.output, dict) and ref in result.output:
            return result.output[ref]
        return from_ctx
    return resolve_ref(ctx, ref)


def evaluate_gate(
    expr: str, action: str, result: ProcessResult, ctx: RunContext
) -> tuple[bool, str]:
    """Return ``(ok, message)`` for a gate expression."""
    expr = expr.strip()
    if not expr:
        return True, ""

    match = _GATE_RE.match(expr)
    if not match:
        return False, f"invalid gate expression {expr!r}"

    ref = match.group("ref")
    op = match.group("op")
    expected = _parse_literal(match.group("expected"))
    actual = _resolve_gate_ref(ref, action, result, ctx)

    try:
        ok = _OPS[op](actual, expected)
    except TypeError as exc:
        return False, f"gate {expr!r} type error: {exc}"

    if ok:
        return True, ""
    return False, f"gate failed: {ref}={actual!r} {op} {expected!r}"
