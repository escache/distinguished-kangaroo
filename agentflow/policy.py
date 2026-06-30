"""Declarative policy engine for autonomous action governance.

Policies constrain what the harness may execute *before* an action runs.
This is the enforcement layer that turns AgentFlow from "verified steps" into
"governed autonomous operations" suitable for production and compliance.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .schema import Component, Spec

_SHELL_CMD_RE = re.compile(
    r"""^shell\s*\(\s*(?:"([^"]*)"|'([^']*)'|cmd\s*=\s*"([^"]*)")\s*\)\s*$"""
)


@dataclass
class PolicyDecision:
    allowed: bool
    rule_id: str = ""
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "rule_id": self.rule_id, "reason": self.reason}


@dataclass
class PolicyDocument:
    """Loaded policy rules (from TOML/JSON)."""

    environment: str = "default"
    deny_shell: list[str] = field(default_factory=list)
    allow_shell: list[str] = field(default_factory=list)
    deny_step_types: list[str] = field(default_factory=list)
    require_gates: bool = False
    deny_actions: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PolicyDocument":
        shell = data.get("shell", {}) if isinstance(data.get("shell"), dict) else {}
        return cls(
            environment=str(data.get("environment", "default")),
            deny_shell=[str(p) for p in shell.get("deny", data.get("deny_shell", []))],
            allow_shell=[str(p) for p in shell.get("allow", data.get("allow_shell", []))],
            deny_step_types=[str(t) for t in data.get("deny_step_types", [])],
            require_gates=bool(data.get("require_gates", False)),
            deny_actions=[str(a) for a in data.get("deny_actions", [])],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "environment": self.environment,
            "shell": {"deny": self.deny_shell, "allow": self.allow_shell},
            "deny_step_types": self.deny_step_types,
            "require_gates": self.require_gates,
            "deny_actions": self.deny_actions,
        }


def load_policy(path: str | Path) -> PolicyDocument:
    """Load a policy document from ``.toml`` or ``.json``."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        import json

        raw = json.loads(text)
    else:
        import tomllib

        raw = tomllib.loads(text)
    section = raw.get("policy", raw)
    if not isinstance(section, dict):
        raise ValueError(f"policy file {path} must contain a [policy] table or object")
    return PolicyDocument.from_dict(section)


def extract_shell_cmd(impl: str) -> str | None:
    """Pull the command string from a compiled ``shell("...")`` impl."""
    match = _SHELL_CMD_RE.match((impl or "").strip())
    if not match:
        return None
    return match.group(1) or match.group(2) or match.group(3)


def _shell_allowed(cmd: str, policy: PolicyDocument) -> PolicyDecision:
    for pattern in policy.deny_shell:
        if fnmatch.fnmatch(cmd, pattern) or fnmatch.fnmatch(cmd.lower(), pattern.lower()):
            return PolicyDecision(
                False,
                "deny_shell",
                f"shell command {cmd!r} matches deny pattern {pattern!r}",
            )
    if policy.allow_shell:
        for pattern in policy.allow_shell:
            if fnmatch.fnmatch(cmd, pattern) or fnmatch.fnmatch(cmd.lower(), pattern.lower()):
                return PolicyDecision(True, "allow_shell", "")
        return PolicyDecision(
            False,
            "allow_shell",
            f"shell command {cmd!r} not in allowlist ({len(policy.allow_shell)} patterns)",
        )
    return PolicyDecision(True, "", "")


def evaluate_component_policy(
    action: str,
    comp: Component | None,
    policy: PolicyDocument,
) -> PolicyDecision:
    """Pre-execution policy check for one component/action."""
    if action in policy.deny_actions:
        return PolicyDecision(False, "deny_actions", f"action {action!r} is denied by policy")

    if comp is None:
        return PolicyDecision(True, "", "")

    if policy.deny_step_types and comp.kind in policy.deny_step_types:
        return PolicyDecision(
            False,
            "deny_step_types",
            f"step type {comp.kind!r} denied for action {action!r}",
        )

    if policy.require_gates and not comp.gates:
        return PolicyDecision(
            False,
            "require_gates",
            f"action {action!r} has no gates (require_gates=true)",
        )

    if comp.kind == "shell" or (comp.impl or "").strip().startswith("shell"):
        cmd = extract_shell_cmd(comp.impl)
        if cmd is not None:
            return _shell_allowed(cmd, policy)

    return PolicyDecision(True, "", "")


def evaluate_pre_action(
    action: str,
    spec: Spec,
    policy: PolicyDocument | None,
) -> PolicyDecision:
    """Return whether an action may execute under the active policy."""
    if policy is None:
        return PolicyDecision(True, "", "")
    comp = spec.components.get(action)
    return evaluate_component_policy(action, comp, policy)


def filter_plan(actions: list[str], spec: Spec, policy: PolicyDocument | None) -> tuple[list[str], list[PolicyDecision]]:
    """Filter a planned action list to policy-allowed actions only."""
    if policy is None:
        return list(actions), []
    allowed: list[str] = []
    denials: list[PolicyDecision] = []
    for action in actions:
        decision = evaluate_pre_action(action, spec, policy)
        if decision.allowed:
            allowed.append(action)
        else:
            denials.append(decision)
    return allowed, denials
