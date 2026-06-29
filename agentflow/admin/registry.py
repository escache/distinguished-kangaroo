"""Action definitions for the admin control plane."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal

ParamType = Literal["string", "integer", "boolean", "choice", "text"]


@dataclass
class ActionParam:
    name: str
    type: ParamType = "string"
    description: str = ""
    required: bool = False
    default: Any = None
    choices: list[str] = field(default_factory=list)


@dataclass
class ActionDefinition:
    id: str
    domain: str
    description: str
    params: list[ActionParam] = field(default_factory=list)
    handler: Callable[..., Any] | None = None  # set at registration


@dataclass
class ActionResult:
    ok: bool
    action: str
    output: Any = None
    error: str | None = None
    duration_s: float = 0.0
    exit_code: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "action": self.action,
            "output": self.output,
            "error": self.error,
            "duration_s": self.duration_s,
            "exit_code": self.exit_code,
        }


_REGISTRY: dict[str, ActionDefinition] = {}


def register(defn: ActionDefinition) -> ActionDefinition:
    if defn.id in _REGISTRY:
        raise ValueError(f"duplicate action id {defn.id!r}")
    _REGISTRY[defn.id] = defn
    return defn


def get_action(action_id: str) -> ActionDefinition | None:
    return _REGISTRY.get(action_id)


def list_actions(domain: str | None = None) -> list[ActionDefinition]:
    items = sorted(_REGISTRY.values(), key=lambda d: (d.domain, d.id))
    if domain:
        items = [d for d in items if d.domain == domain]
    return items


def action_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": d.id,
            "domain": d.domain,
            "description": d.description,
            "params": [
                {
                    "name": p.name,
                    "type": p.type,
                    "description": p.description,
                    "required": p.required,
                    "default": p.default,
                    "choices": p.choices,
                }
                for p in d.params
            ],
        }
        for d in list_actions()
    ]


def domains() -> list[str]:
    return sorted({d.domain for d in _REGISTRY.values()})
