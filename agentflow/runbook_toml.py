"""TOML serialization for runbooks (stdlib ``tomllib`` for parsing)."""

from __future__ import annotations

import tomllib
from typing import Any

RUNBOOK_MEDIA_TYPE = "text/vnd.agentflow.runbook+toml; charset=utf-8"


def _toml_literal(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def _emit_params(lines: list[str], base: str, params: dict[str, Any]) -> None:
    scalars: dict[str, Any] = {}
    for key, value in params.items():
        if isinstance(value, dict):
            lines.append(f"[{base}.{key}]")
            for sub_key, sub_value in value.items():
                lines.append(f"{sub_key} = {_toml_literal(sub_value)}")
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            for item in value:
                lines.append(f"[[{base}.{key}]]")
                for sub_key, sub_value in item.items():
                    lines.append(f"{sub_key} = {_toml_literal(sub_value)}")
        else:
            scalars[key] = value
    if scalars:
        lines.append(f"[{base}]")
        for key, value in scalars.items():
            if isinstance(value, list):
                rendered = ", ".join(_toml_literal(item) for item in value)
                lines.append(f"{key} = [{rendered}]")
            else:
                lines.append(f"{key} = {_toml_literal(value)}")


def to_toml(runbook: Any) -> str:
    """Serialize a runbook object (``name``, ``description``, ``steps``) to TOML."""
    lines = [
        f"name = {_toml_literal(runbook.name)}",
    ]
    if runbook.description:
        lines.append(f"description = {_toml_literal(runbook.description)}")
    for step in runbook.steps:
        lines.append("")
        lines.append("[[steps]]")
        lines.append(f"id = {_toml_literal(step.id)}")
        lines.append(f"type = {_toml_literal(step.type)}")
        if step.name:
            lines.append(f"name = {_toml_literal(step.name)}")
        if step.depends_on:
            rendered = ", ".join(_toml_literal(item) for item in step.depends_on)
            lines.append(f"depends_on = [{rendered}]")
        if step.continue_on_error:
            lines.append("continue_on_error = true")
        if step.params:
            _emit_params(lines, "steps.params", step.params)
    return "\n".join(lines).rstrip() + "\n"


def parse_toml(text: str) -> dict[str, Any]:
    """Parse TOML runbook text into a dict."""
    data = tomllib.loads(text)
    if not isinstance(data, dict):
        raise ValueError("runbook TOML must be a table at the root")
    return data


def runbook_manifest_toml(runbooks: dict[str, str]) -> str:
    """Build a TOML manifest for ``GET /api/runbooks``."""
    lines = ["# agentflow runbook manifest", "", "[runbooks]"]
    for name in sorted(runbooks):
        lines.append(f'{name} = "/api/runbooks/{name}"')
    return "\n".join(lines) + "\n"
