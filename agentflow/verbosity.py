"""Stdout formatting helpers for CLI run output."""

from __future__ import annotations

import argparse
import json
from typing import Any

from .harness import ActionOutcome

STATUS_MARKER = {"passed": "ok", "failed": "XX", "skipped": "--"}


def verbosity_parent() -> argparse.ArgumentParser:
    """Shared ``-v`` / ``-q`` flags for execution subcommands."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase stdout detail (-v summaries, -vv full step output).",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Minimal one-line-per-step output.",
    )
    return parser


def effective_verbosity(args: argparse.Namespace, *, base: int = 1) -> int:
    """Map CLI flags to a numeric verbosity level."""
    if getattr(args, "quiet", False):
        return 0
    return base + int(getattr(args, "verbose", 0) or 0)


def _duration_s(started: float | None, finished: float | None, output: Any) -> str:
    if isinstance(output, dict) and output.get("duration_s") is not None:
        return f"{output['duration_s']}s"
    if started is not None and finished is not None and finished >= started:
        return f"{round(finished - started, 4)}s"
    return ""


def output_hint(output: Any, *, max_len: int = 160) -> str:
    """Compact, human-readable summary of structured step output."""
    if output is None:
        return ""
    if isinstance(output, dict):
        parts: list[str] = []
        if output.get("dry_run"):
            parts.append("dry-run")
        if "exit" in output and output["exit"] is not None:
            parts.append(f"exit={output['exit']}")
        if "status" in output:
            parts.append(f"status={output['status']}")
        if "checked" in output:
            parts.append(f"checked={output['checked']}")
        if "failures" in output and output["failures"]:
            parts.append(f"failures={len(output['failures'])}")
        if "error" in output and output["error"]:
            parts.append(str(output["error"])[:60])
        if parts:
            return " | ".join(parts)
        if len(output) <= 6 and all(
            isinstance(v, (str, int, float, bool)) or v is None for v in output.values()
        ):
            return ", ".join(f"{k}={v}" for k, v in output.items())
        text = json.dumps(output, default=str, separators=(",", ":"))
    else:
        text = str(output)
    if len(text) > max_len:
        return text[: max_len - 3] + "..."
    return text


def _failure_detail(outcome: ActionOutcome) -> str:
    if outcome.result and outcome.result.error:
        return outcome.result.error
    if outcome.reason:
        return outcome.reason
    return ""


def format_action_outcome(
    outcome: ActionOutcome,
    *,
    seq: int | None = None,
    total: int | None = None,
    step_type: str | None = None,
    step_name: str | None = None,
    started_at: float | None = None,
    finished_at: float | None = None,
    output: Any = None,
    verbosity: int = 1,
) -> list[str]:
    """Return lines to print for one harness/runbook step outcome."""
    marker = STATUS_MARKER.get(outcome.status, "??")
    prefix = f"  [{marker}]"
    if verbosity > 0 and seq is not None and total is not None:
        prefix += f" {seq}/{total}"
    prefix += f" {outcome.action}"
    if verbosity > 0 and step_type:
        prefix += f" ({step_type})"
    prefix += f" x{outcome.attempts}"

    lines: list[str] = []
    payload = output if output is not None else (outcome.result.output if outcome.result else None)

    if verbosity <= 0:
        detail = _failure_detail(outcome)
        if detail:
            lines.append(f"{prefix}  ({detail})")
        else:
            lines.append(prefix)
        return lines

    extras: list[str] = []
    duration = _duration_s(started_at, finished_at, payload)
    if duration:
        extras.append(duration)
    hint = output_hint(payload)
    if hint:
        extras.append(hint)
    if extras:
        prefix += "  " + "  ".join(extras)

    detail = _failure_detail(outcome)
    if detail and outcome.status != "passed":
        prefix += f"  ({detail})"
    lines.append(prefix)

    if verbosity >= 1 and step_name and step_name != outcome.action:
        lines.append(f"       {step_name}")

    if verbosity >= 2 and outcome.result and outcome.result.logs:
        for log_line in outcome.result.logs:
            lines.append(f"       log: {log_line}")

    if verbosity >= 3 and payload is not None:
        text = json.dumps(payload, indent=2, default=str)
        for log_line in text.splitlines():
            lines.append(f"       {log_line}")

    return lines


def print_action_outcomes(
    outcomes: list[ActionOutcome],
    *,
    steps_by_id: dict[str, Any] | None = None,
    stored_steps: list[dict[str, Any]] | None = None,
    verbosity: int = 1,
) -> None:
    """Print harness or runbook outcomes with optional runbook metadata."""
    total = len(outcomes)
    stored_by_action = {s["action"]: s for s in (stored_steps or [])}

    for index, outcome in enumerate(outcomes, start=1):
        stored = stored_by_action.get(outcome.action, {})
        step = (steps_by_id or {}).get(outcome.action)
        step_type = stored.get("type") or (getattr(step, "type", None) if step else None)
        step_name = getattr(step, "name", None) if step else None
        lines = format_action_outcome(
            outcome,
            seq=index,
            total=total,
            step_type=step_type,
            step_name=step_name,
            started_at=stored.get("started_at"),
            finished_at=stored.get("finished_at"),
            output=stored.get("output") if stored else None,
            verbosity=verbosity,
        )
        for line in lines:
            print(line)


def print_runbook_header(
    runbook_name: str,
    *,
    goal: str = "",
    step_count: int = 0,
    store_path: str = "",
    input_path: str = "",
    verbosity: int = 1,
) -> None:
    if verbosity <= 0:
        return
    print(f"Runbook: {runbook_name} ({step_count} steps)")
    if goal:
        print(f"Goal:    {goal}")
    if input_path:
        print(f"Source:  {input_path}")
    if store_path:
        print(f"Store:   {store_path}")
    print()
