"""Execute registered admin actions."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from ..config import Config
from .registry import ActionDefinition, ActionParam, ActionResult, get_action, list_actions


@dataclass
class AdminContext:
    config: Config
    store_path: str | None = None

    @property
    def store_abs(self) -> str:
        return self.store_path or self.config.store_abs()


def _coerce_value(param: ActionParam, raw: Any) -> Any:
    if raw is None or raw == "":
        return param.default
    if param.type == "integer":
        return int(raw)
    if param.type == "boolean":
        if isinstance(raw, bool):
            return raw
        return str(raw).lower() in ("1", "true", "yes", "on")
    return str(raw) if raw is not None else None


def validate_params(defn: ActionDefinition, params: dict[str, Any]) -> dict[str, Any]:
    resolved: dict[str, Any] = {}
    for spec in defn.params:
        raw = params.get(spec.name, spec.default)
        if spec.required and (raw is None or raw == ""):
            raise ValueError(f"action {defn.id!r} requires parameter {spec.name!r}")
        value = _coerce_value(spec, raw)
        if spec.choices and value is not None and str(value) not in spec.choices:
            raise ValueError(
                f"parameter {spec.name!r} must be one of {spec.choices}, got {value!r}"
            )
        if value is not None and value != "":
            resolved[spec.name] = value
        elif spec.default is not None:
            resolved[spec.name] = spec.default
    return resolved


def execute(ctx: AdminContext, action_id: str, params: dict[str, Any] | None = None) -> ActionResult:
    defn = get_action(action_id)
    if defn is None:
        return ActionResult(False, action_id, error=f"unknown action {action_id!r}", exit_code=1)
    if defn.handler is None:
        return ActionResult(False, action_id, error="action has no handler", exit_code=1)
    started = time.time()
    try:
        clean = validate_params(defn, params or {})
        output = defn.handler(ctx, clean)
        duration = round(time.time() - started, 4)
        if isinstance(output, ActionResult):
            output.duration_s = duration or output.duration_s
            return output
        exit_code = 0
        if isinstance(output, dict) and "exit_code" in output:
            exit_code = int(output.pop("exit_code"))
        ok = exit_code == 0
        return ActionResult(
            ok=ok,
            action=action_id,
            output=output,
            duration_s=duration,
            exit_code=exit_code,
        )
    except Exception as exc:
        return ActionResult(
            False,
            action_id,
            error=str(exc),
            duration_s=round(time.time() - started, 4),
            exit_code=2,
        )


def get_registry():
    """Import handlers to populate registry, then return catalog helpers."""
    from . import handlers  # noqa: F401

    return list_actions, get_action
