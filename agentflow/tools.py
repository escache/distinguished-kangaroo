"""Policy-wrapped tool adapter (MCP-style external tool boundary)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .context import RunContext
from .policy import PolicyDocument, evaluate_pre_action
from .schema import Spec
from .tracing import Tracer

ToolFn = Callable[[RunContext, dict[str, Any]], Any]


@dataclass
class ToolResult:
    ok: bool
    output: Any = None
    error: str = ""
    policy_rule: str = ""
    action: str = ""


@dataclass
class PolicyWrappedTool:
    """Wrap an external tool with policy pre-check and structured tracing."""

    name: str
    fn: ToolFn
    policy: PolicyDocument | None = None
    spec: Spec | None = None
    tracer: Tracer = field(default_factory=Tracer)

    def invoke(self, ctx: RunContext, params: dict[str, Any] | None = None) -> ToolResult:
        params = params or {}
        action = f"tool:{self.name}"
        if self.policy is not None and self.spec is not None:
            decision = evaluate_pre_action(action, self.spec, self.policy)
            if not decision.allowed:
                msg = f"policy denied ({decision.rule_id}): {decision.reason}"
                self.tracer.emit("tool_denied", action, status="failed", detail=msg)
                return ToolResult(
                    ok=False,
                    error=msg,
                    policy_rule=decision.rule_id,
                    action=action,
                )
        self.tracer.emit("tool_start", action, detail=str(sorted(params)))
        try:
            output = self.fn(ctx, params)
        except Exception as exc:
            msg = f"tool raised {exc!r}"
            self.tracer.emit("tool_fail", action, status="failed", detail=msg)
            return ToolResult(ok=False, error=msg, action=action)
        self.tracer.emit("tool_pass", action, status="passed")
        return ToolResult(ok=True, output=output, action=action)
