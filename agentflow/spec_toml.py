"""TOML serialization for agent-facing Spec documents (stdlib ``tomllib``)."""

from __future__ import annotations

import tomllib
from typing import Any

SPEC_MEDIA_TYPE = "text/vnd.agentflow.spec+toml; charset=utf-8"


def _literal(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def _string_list(values: list[str]) -> str:
    return "[" + ", ".join(_literal(v) for v in values) + "]"


def _parse_flow_param(part: str) -> dict[str, str]:
    part = part.strip()
    default: str | None = None
    if "=" in part:
        left, default = part.split("=", 1)
        default = default.strip().strip('"').strip("'")
    else:
        left = part
    if ":" in left:
        name, typ = left.split(":", 1)
    else:
        name, typ = left, "string"
    out: dict[str, str] = {"name": name.strip(), "type": typ.strip()}
    if default is not None:
        out["default"] = default
    return out


def to_toml_dict(data: dict[str, Any]) -> str:
    """Serialize a spec dict (``components`` + ``flows``) to TOML."""
    lines: list[str] = []
    for raw in data.get("components", {}).values():
        lines.append("[[components]]")
        for key, value in raw.items():
            if key == "name":
                lines.append(f"name = {_literal(value)}")
            elif isinstance(value, list):
                if value:
                    lines.append(f"{key} = {_string_list(value)}")
            elif value not in ("", 0, None, False):
                lines.append(f"{key} = {_literal(value)}")
        lines.append("")
    for raw in data.get("flows", []):
        lines.append("[[flows]]")
        lines.append(f"name = {_literal(raw.get('name', ''))}")
        stages = raw.get("stages", [])
        if stages:
            lines.append(f"stages = {_string_list(stages)}")
        if raw.get("source_line"):
            lines.append(f"source_line = {int(raw['source_line'])}")
        params = raw.get("params", [])
        if params:
            # [[flows.params]] not used — inline as name:type strings
            param_strs = []
            for p in params:
                if not isinstance(p, dict):
                    continue
                name = p.get("name", "")
                typ = p.get("type", "string")
                default = p.get("default")
                if default is not None:
                    param_strs.append(f"{name}:{typ}={default}")
                else:
                    param_strs.append(f"{name}:{typ}")
            if param_strs:
                lines.append(f"params = {_string_list(param_strs)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def parse_toml(text: str) -> dict[str, Any]:
    """Parse TOML spec text into the dict shape used by :class:`~agentflow.schema.Spec`."""
    raw = tomllib.loads(text)
    if not isinstance(raw, dict):
        raise ValueError("spec TOML must be a table at the root")
    components_list = raw.get("components", [])
    if not isinstance(components_list, list):
        raise ValueError("spec TOML [[components]] must be an array of tables")
    flows_list = raw.get("flows", [])
    if not isinstance(flows_list, list):
        raise ValueError("spec TOML [[flows]] must be an array of tables")
    components: dict[str, Any] = {}
    for item in components_list:
        if not isinstance(item, dict) or not item.get("name"):
            raise ValueError("each [[components]] entry requires a name")
        name = item["name"]
        components[name] = {
            "name": name,
            "kind": item.get("kind", "generic"),
            "responsibility": item.get("responsibility", ""),
            "inputs": item.get("inputs", []) or [],
            "outputs": item.get("outputs", []) or [],
            "depends_on": item.get("depends_on", []) or [],
            "verify": item.get("verify", []) or [],
            "gates": item.get("gates", []) or [],
            "gate_lines": item.get("gate_lines", []) or [],
            "impl": item.get("impl", "") or "",
            "produces": item.get("produces", []) or [],
            "policies": item.get("policies", []) or [],
            "approve": item.get("approve", "") or "",
            "source_lines": item.get("source_lines", []) or [],
            "relay": item.get("relay", "") or "",
            "section": item.get("section", "") or "",
        }
    flows = []
    for item in flows_list:
        if not isinstance(item, dict):
            continue
        flows.append(
            {
                "name": item.get("name", ""),
                "stages": item.get("stages", []) or [],
                "source_line": int(item.get("source_line", 0) or 0),
                "params": [
                    _parse_flow_param(str(part))
                    for part in (item.get("params") or [])
                ],
            }
        )
    return {"components": components, "flows": flows}
