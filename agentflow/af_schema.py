"""Context schema inference for AgentFlow programs.

Maps each component ``do`` to the refs and fields visible to downstream
gates — the static half of the language type system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .af_ast import AfComponent, AfFlow, AfProgram

_SET_KEY_RE = re.compile(
    r"""^set\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:"[^"]*"|'[^']*'|[^)]+)\s*\)\s*$"""
)

# Fields recorded by each stdlib ``do`` kind under the component id.
_KIND_FIELDS: dict[str, frozenset[str]] = {
    "shell": frozenset({"exit", "stdout", "stderr", "duration_s"}),
    "noop": frozenset({"noop"}),
    "gate": frozenset({"noop"}),
    "check": frozenset(),
    "set": frozenset(),
}


def _kind_for(comp: AfComponent) -> str:
    do = (comp.do or "").strip()
    if do.startswith("shell"):
        return "shell"
    if do.startswith("set"):
        return "set"
    if do.startswith("check"):
        return "check"
    if do.startswith("noop") or not do:
        return "gate" if not do else "noop"
    return "noop"


def infer_scalar_keys(comp: AfComponent) -> set[str]:
    """Top-level context keys written by a ``set()`` component."""
    keys: set[str] = set(comp.produces)
    do = (comp.do or "").strip()
    match = _SET_KEY_RE.match(do)
    if match:
        keys.add(match.group(1))
    return keys


def infer_struct_fields(comp: AfComponent) -> frozenset[str]:
    """Fields available under ``<component>.<field>`` after this step runs."""
    if comp.produces:
        return frozenset(comp.produces)
    kind = _kind_for(comp)
    if kind == "set":
        return frozenset()
    return _KIND_FIELDS.get(kind, frozenset())


def infer_export_fields(comp: AfComponent) -> frozenset[str]:
    """Fields a step exposes to downstream gates (explicit ``produces`` only)."""
    return frozenset(comp.produces)


@dataclass
class ContextEnv:
    """Bindings visible when type-checking a component's gates."""

    scalars: set[str] = field(default_factory=set)
    structs: dict[str, frozenset[str]] = field(default_factory=dict)

    def clone(self) -> "ContextEnv":
        return ContextEnv(set(self.scalars), dict(self.structs))

    def merge_component(self, comp: AfComponent) -> None:
        self.scalars.update(infer_scalar_keys(comp))
        fields = infer_export_fields(comp)
        if fields:
            self.structs[comp.name] = fields

    def merge_flow_params(self, flow: AfFlow) -> None:
        for param in flow.params:
            self.scalars.add(param.name)


def env_before_stage(program: AfProgram, flow: AfFlow, stage: str) -> ContextEnv:
    """Context bindings accumulated before ``stage`` runs in ``flow``."""
    env = ContextEnv()
    env.merge_flow_params(flow)
    for name in flow.stages:
        if name == stage:
            break
        comp = program.components.get(name)
        if comp:
            env.merge_component(comp)
    return env


def env_for_action(program: AfProgram, flow: AfFlow, action: str) -> ContextEnv:
    """Bindings visible when checking gates on ``action`` (includes its own output fields)."""
    env = env_before_stage(program, flow, action)
    comp = program.components.get(action)
    if comp:
        env.scalars.update(infer_scalar_keys(comp))
        fields = infer_struct_fields(comp)
        if fields or _kind_for(comp) in ("shell", "noop", "gate"):
            env.structs[action] = fields or infer_struct_fields(comp)
    return env
