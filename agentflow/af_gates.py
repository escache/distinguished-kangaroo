"""Runtime gate expressions for AgentFlow programs.

A ``gate`` is a postcondition checked after each action runs. Expressions are
deliberately small so they are easy for humans and agents to emit reliably.

Multiple gates on one component use AND semantics — all must pass.

Supported forms (v0):

- ``ref op value`` — compare a resolved reference to a literal
  (``exit == 0``, ``run_tests.exit == 0``, ``version == "1.4.2"``)
- ``exists ref`` — reference is not ``None`` (``exists version``, ``exists run_tests.exit``)
- ``ref contains "text"`` — substring match on a string ref (``build.stdout contains "building"``)

References resolve against the current step's ``output`` first (for bare field
names like ``exit``), then against ``ctx.state`` (dotted paths).
"""

from __future__ import annotations

import re
from typing import Any

from .context import ProcessResult, RunContext
from .steptypes import resolve_ref

_COMPARE_RE = re.compile(
    r"^"
    r"(?P<ref>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)"
    r"\s*(?P<op>==|!=|<=|>=|<|>)"
    r"\s*"
    r"(?P<expected>.+)"
    r"$"
)
_EXISTS_RE = re.compile(
    r"^exists\s+(?P<ref>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*$",
    re.IGNORECASE,
)
_CONTAINS_RE = re.compile(
    r"^(?P<ref>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s+contains\s+(?P<expected>.+)$",
    re.IGNORECASE,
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
    # Shorthand for the running action's structured output.
    if ref == "exit" and isinstance(result.output, dict):
        return result.output.get("exit")
    if ref == "ok":
        return result.ok
    if ref.startswith("output.") and isinstance(result.output, dict):
        return resolve_ref(ctx, ref.replace("output.", f"{action}."))
    if "." in ref:
        root, field = ref.split(".", 1)
        if root == action and isinstance(result.output, dict) and field in result.output:
            return result.output[field]
        return resolve_ref(ctx, ref)
    if isinstance(result.output, dict) and ref in result.output:
        return result.output[ref]
    resolved = resolve_ref(ctx, ref)
    if resolved is not None:
        return resolved
    if isinstance(result.output, dict) and ref in result.output:
        return result.output[ref]
    return resolved


def evaluate_gate(
    expr: str, action: str, result: ProcessResult, ctx: RunContext
) -> tuple[bool, str]:
    """Return ``(ok, message)`` for a single gate expression."""
    expr = expr.strip()
    if not expr:
        return True, ""

    exists = _EXISTS_RE.match(expr)
    if exists:
        ref = exists.group("ref")
        actual = _resolve_gate_ref(ref, action, result, ctx)
        if actual is not None:
            return True, ""
        return False, f"gate failed: exists {ref} (got None)"

    contains = _CONTAINS_RE.match(expr)
    if contains:
        ref = contains.group("ref")
        expected = _parse_literal(contains.group("expected"))
        actual = _resolve_gate_ref(ref, action, result, ctx)
        if actual is not None and str(expected) in str(actual):
            return True, ""
        return False, f"gate failed: {ref}={actual!r} does not contain {expected!r}"

    match = _COMPARE_RE.match(expr)
    if not match:
        return False, f"invalid gate expression {expr!r}"

    ref = match.group("ref")
    op = match.group("op")
    expected_raw = match.group("expected").strip()
    if "." in expected_raw and re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*", expected_raw
    ):
        expected = _resolve_gate_ref(expected_raw, action, result, ctx)
    else:
        expected = _parse_literal(expected_raw)
    actual = _resolve_gate_ref(ref, action, result, ctx)

    try:
        ok = _OPS[op](actual, expected)
    except TypeError as exc:
        return False, f"gate {expr!r} type error: {exc}"

    if ok:
        return True, ""
    return False, f"gate failed: {ref}={actual!r} {op} {expected!r}"


def evaluate_gates(
    expressions: list[str],
    action: str,
    result: ProcessResult,
    ctx: RunContext,
) -> tuple[bool, str]:
    """Evaluate every gate; all must pass (AND). Returns first failure."""
    for expr in expressions:
        ok, msg = evaluate_gate(expr, action, result, ctx)
        if not ok:
            return False, msg
    return True, ""
