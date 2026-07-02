"""Shared helpers for life-framework operational adapters."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..context import ProcessResult, RunContext


def workdir(ctx: RunContext) -> Path:
    root = os.environ.get("AGENTFLOW_LIFE_WORKDIR") or ctx.state.get("_life_workdir")
    if not root:
        root = "/tmp/agentflow-life"
    path = Path(str(root))
    path.mkdir(parents=True, exist_ok=True)
    ctx.set("_life_workdir", str(path))
    return path


def ok_result(
    action: str,
    message: str,
    *,
    ctx: RunContext,
    extra: dict[str, Any] | None = None,
) -> ProcessResult:
    output: dict[str, Any] = {
        "exit": 0,
        "stdout": f"[{action}] {message}",
        "stderr": "",
    }
    if extra:
        output.update(extra)
    ctx.set(action, output)
    return ProcessResult(action, ok=True, output=output)


def fail_result(
    action: str,
    error: str,
    *,
    ctx: RunContext,
    stdout: str = "",
) -> ProcessResult:
    output = {"exit": 1, "stdout": stdout, "stderr": error}
    ctx.set(action, output)
    return ProcessResult(action, ok=False, output=output, error=error)


def require_children(ctx: RunContext, action: str, children: list[str]) -> ProcessResult | None:
    for child in children:
        data = ctx.state.get(child)
        if not isinstance(data, dict) or data.get("exit") != 0:
            return fail_result(
                action,
                f"upstream checkpoint failed or missing: {child}",
                ctx=ctx,
            )
    return None
