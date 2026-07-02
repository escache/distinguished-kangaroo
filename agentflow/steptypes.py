"""Real, executable step types for runbooks.

These replace the scaffold's stubs with process functions that *do something*:
run a shell command, make an HTTP request, assert a condition, or set a value.
Each builder takes a :class:`~agentflow.runbook.Step` and returns a process
function ``(RunContext) -> ProcessResult`` compatible with the harness.

Only the standard library is used (``subprocess``, ``urllib``), so the core stays
dependency-free. Each step writes its structured output to ``ctx`` under the step
id, so later steps (and ``check`` assertions) can reference it via dotted paths
like ``build.exit`` or ``health.status``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from .context import ProcessResult, RunContext
from .registry import ProcessFn

# An HTTP transport: (url, method, headers, data, timeout) -> (status, body, headers)
HttpOpener = Callable[..., "tuple[int, str, dict]"]

_TEMPLATE_RE = re.compile(r"\{\{([^}]+)\}\}")


def resolve_ref(ctx: RunContext, ref: Any) -> Any:
    """Resolve a dotted reference (``"build.exit"``) into ``ctx.state``.

    Non-string refs are returned as-is (treated as literals). A leading ``$`` is
    stripped so both ``$build.exit`` and ``build.exit`` work.
    """
    if not isinstance(ref, str):
        return ref
    if ref.startswith("$env:"):
        return os.environ.get(ref[5:], "")
    key = ref[1:] if ref.startswith("$") else ref
    parts = key.split(".")
    current: Any = ctx.state
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def resolve_template(ctx: RunContext, text: str) -> str:
    """Replace ``{{step.field}}`` placeholders from ``ctx.state``."""

    def repl(match: re.Match[str]) -> str:
        value = resolve_ref(ctx, match.group(1).strip())
        return "" if value is None else str(value)

    return _TEMPLATE_RE.sub(repl, text)


def resolve_value(ctx: RunContext, value: Any) -> Any:
    """Resolve env refs, context refs, and templates in params."""
    if isinstance(value, str):
        if value.startswith("$env:"):
            return os.environ.get(value[5:], "")
        if value.startswith("$") and not value.startswith("{{"):
            resolved = resolve_ref(ctx, value)
            return value if resolved is None and "." not in value.lstrip("$") else resolved
        if "{{" in value:
            return resolve_template(ctx, value)
        return value
    if isinstance(value, dict):
        return {k: resolve_value(ctx, v) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_value(ctx, v) for v in value]
    return value


# --------------------------------------------------------------------------- #
# shell
# --------------------------------------------------------------------------- #
def build_shell(step) -> ProcessFn:
    params = step.params
    cmd = params.get("cmd")
    cwd = params.get("cwd")
    timeout = params.get("timeout", 300)
    expect_exit = params.get("expect_exit", 0)
    shell = isinstance(cmd, str)

    def process(ctx: RunContext) -> ProcessResult:
        resolved_cmd = resolve_value(ctx, cmd)
        if resolved_cmd is None:
            return ProcessResult(step.id, ok=False, error="shell step requires 'cmd'")
        started = time.time()
        try:
            completed = subprocess.run(
                resolved_cmd,
                shell=shell,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            output = {"exit": None, "stdout": "", "stderr": "timeout", "duration_s": timeout}
            ctx.set(step.id, output)
            return ProcessResult(step.id, ok=False, output=output, error="command timed out")
        output = {
            "exit": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "duration_s": round(time.time() - started, 4),
        }
        ctx.set(step.id, output)
        ok = completed.returncode == expect_exit
        error = None if ok else f"exit {completed.returncode} != expected {expect_exit}"
        return ProcessResult(step.id, ok=ok, output=output, error=error)

    return process


# --------------------------------------------------------------------------- #
# http
# --------------------------------------------------------------------------- #
def _default_http_opener(url, method, headers, data, timeout):
    request = urllib.request.Request(url, method=method, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, body, dict(resp.headers)
    except urllib.error.HTTPError as exc:  # 4xx/5xx still carry a status
        body = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else ""
        return exc.code, body, dict(getattr(exc, "headers", {}) or {})


def build_http(step, opener: HttpOpener | None = None) -> ProcessFn:
    params = step.params
    opener = opener or _default_http_opener
    url = params.get("url")
    method = params.get("method", "GET").upper()
    headers = params.get("headers")
    body = params.get("body")
    timeout = params.get("timeout", 30)
    expect_status_lt = params.get("expect_status_lt", 400)
    expect_status = params.get("expect_status")  # exact match if provided
    dry_run_param = params.get("dry_run")

    def process(ctx: RunContext) -> ProcessResult:
        resolved_url = resolve_value(ctx, url)
        dry_run = bool(dry_run_param) if dry_run_param is not None else not resolved_url
        if dry_run or not resolved_url:
            simulated_status = expect_status if expect_status is not None else 200
            output = {
                "dry_run": True,
                "url": resolved_url or None,
                "method": method,
                "status": simulated_status,
            }
            ctx.set(step.id, output)
            return ProcessResult(step.id, ok=True, output=output, logs=["http dry-run (no request)"])
        resolved_body = resolve_value(ctx, body) if body is not None else None
        resolved_headers = resolve_value(ctx, headers) if headers is not None else None
        data = None
        if resolved_body is not None:
            data = (
                resolved_body.encode("utf-8")
                if isinstance(resolved_body, str)
                else json.dumps(resolved_body).encode()
            )
        started = time.time()
        try:
            status, resp_body, resp_headers = opener(
                resolved_url, method, resolved_headers, data, timeout
            )
        except Exception as exc:
            output = {"error": repr(exc)}
            ctx.set(step.id, output)
            return ProcessResult(step.id, ok=False, output=output, error=f"request failed: {exc!r}")
        output = {
            "status": status,
            "body": resp_body,
            "headers": resp_headers,
            "duration_s": round(time.time() - started, 4),
        }
        ctx.set(step.id, output)
        if expect_status is not None:
            ok = status == expect_status
            error = None if ok else f"status {status} != expected {expect_status}"
        else:
            ok = status < expect_status_lt
            error = None if ok else f"status {status} >= {expect_status_lt}"
        return ProcessResult(step.id, ok=ok, output=output, error=error)

    return process


# --------------------------------------------------------------------------- #
# check / assert
# --------------------------------------------------------------------------- #
_OPS: dict[str, Callable[[Any, Any], bool]] = {
    "exists": lambda a, _b: a is not None,
    "equals": lambda a, b: a == b,
    "not_equals": lambda a, b: a != b,
    "lt": lambda a, b: a < b,
    "le": lambda a, b: a <= b,
    "gt": lambda a, b: a > b,
    "ge": lambda a, b: a >= b,
    "contains": lambda a, b: b in a if a is not None else False,
    "in": lambda a, b: a in b if b is not None else False,
}


def _evaluate(ctx: RunContext, assertion: dict) -> tuple[bool, str]:
    ref = assertion.get("ref")
    op = assertion.get("op", "exists")
    expected = assertion.get("value")
    if op not in _OPS:
        return False, f"unknown op {op!r}"
    actual = resolve_ref(ctx, ref)
    try:
        ok = _OPS[op](actual, expected)
    except Exception as exc:
        return False, f"check {ref} {op} {expected!r} raised {exc!r}"
    return ok, "" if ok else f"check failed: {ref}={actual!r} {op} {expected!r}"


def build_check(step) -> ProcessFn:
    params = step.params
    assertions = params.get("assertions")
    if assertions is None:
        # allow a single inline assertion
        assertions = [params] if params.get("ref") else []

    def process(ctx: RunContext) -> ProcessResult:
        if not assertions:
            return ProcessResult(step.id, ok=False, error="check step requires assertions")
        failures = []
        for assertion in assertions:
            ok, msg = _evaluate(ctx, assertion)
            if not ok:
                failures.append(msg)
        output = {"checked": len(assertions), "failures": failures}
        ctx.set(step.id, output)
        return ProcessResult(
            step.id,
            ok=not failures,
            output=output,
            error="; ".join(failures) if failures else None,
        )

    return process


# --------------------------------------------------------------------------- #
# set / noop
# --------------------------------------------------------------------------- #
def build_set(step) -> ProcessFn:
    params = step.params
    values = params.get("values")
    if values is None and "key" in params:
        values = {params["key"]: params.get("value")}

    def process(ctx: RunContext) -> ProcessResult:
        if not values:
            return ProcessResult(step.id, ok=False, error="set step requires 'values' or 'key'")
        resolved = {key: resolve_value(ctx, value) for key, value in values.items()}
        for key, value in resolved.items():
            ctx.set(key, value)
        ctx.set(step.id, dict(resolved))
        return ProcessResult(step.id, ok=True, output=dict(resolved))

    return process


def build_noop(step) -> ProcessFn:
    def process(ctx: RunContext) -> ProcessResult:
        ctx.set(step.id, {"noop": True})
        return ProcessResult(step.id, ok=True, output={"noop": True})

    return process


# --------------------------------------------------------------------------- #
# webhook (Slack / generic JSON POST)
# --------------------------------------------------------------------------- #
def build_webhook(step, opener: HttpOpener | None = None) -> ProcessFn:
    params = step.params
    opener = opener or _default_http_opener

    def process(ctx: RunContext) -> ProcessResult:
        url = resolve_value(ctx, params.get("url", ""))
        dry_run = bool(params.get("dry_run", not url))
        message = resolve_value(ctx, params.get("message", ""))
        title = resolve_value(ctx, params.get("title", "agentflow notification"))
        fmt = params.get("format", "json")
        timeout = params.get("timeout", 15)

        if fmt == "slack":
            payload = {"text": message or title}
        else:
            payload = params.get("body") or {"title": title, "message": message, "run": ctx.get("_run")}

        payload = resolve_value(ctx, payload)
        body_bytes = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}

        if dry_run or not url:
            output = {"dry_run": True, "url": url or None, "payload": payload}
            ctx.set(step.id, output)
            return ProcessResult(step.id, ok=True, output=output, logs=["webhook dry-run (no POST)"])

        started = time.time()
        try:
            status, resp_body, _ = opener(url, "POST", headers, body_bytes, timeout)
        except Exception as exc:
            output = {"error": repr(exc), "payload": payload}
            ctx.set(step.id, output)
            return ProcessResult(step.id, ok=False, output=output, error=f"webhook failed: {exc!r}")

        output = {
            "status": status,
            "body": resp_body[:500],
            "duration_s": round(time.time() - started, 4),
            "payload": payload,
        }
        ctx.set(step.id, output)
        ok = status < 400
        return ProcessResult(
            step.id,
            ok=ok,
            output=output,
            error=None if ok else f"webhook status {status}",
        )

    return process


STEP_TYPES: dict[str, Callable[[Any], ProcessFn]] = {
    "shell": build_shell,
    "http": build_http,
    "check": build_check,
    "set": build_set,
    "noop": build_noop,
    "webhook": build_webhook,
}


def build_process(step) -> ProcessFn:
    """Build the process function for a step based on its ``type``."""
    builder = STEP_TYPES.get(step.type)
    if builder is None:
        raise ValueError(f"unknown step type {step.type!r} (known: {', '.join(sorted(STEP_TYPES))})")
    return builder(step)
