"""Agent-oriented `.af` emission with typecheck repair."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .af_parser import parse_text
from .af_typecheck import typecheck_program

_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class EmitRequest:
    goal: str
    stages: list[str] = field(default_factory=list)
    flow_name: str = "main"
    param_name: str = ""
    param_type: str = "string"
    param_default: str = ""


def _sanitize_stage(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_]", "_", name.strip())
    if not name or name[0].isdigit():
        name = f"step_{name}"
    return name


def emit_program(req: EmitRequest) -> str:
    """Emit a minimal valid `.af` program from structured input."""
    stages = [_sanitize_stage(s) for s in req.stages if s.strip()]
    if len(stages) < 2:
        raise ValueError("emit requires at least two stages")

    lines: list[str] = [f"# emitted for: {req.goal.strip()}", ""]
    if req.param_name:
        default = f' = "{req.param_default}"' if req.param_default else ""
        lines.append(f"flow {req.flow_name}({req.param_name}: {req.param_type}{default}) {{")
    else:
        lines.append(f"flow {req.flow_name} {{")
    lines.append(f"  {' -> '.join(stages)}")
    lines.append("}")
    lines.append("")

    prev = ""
    for idx, stage in enumerate(stages):
        lines.append(f"component {stage} {{")
        lines.append(f'  responsibility: "{req.goal.strip()} — {stage}"')
        if prev:
            lines.append(f"  depends_on: {prev}")
        if idx == 0 and req.param_name:
            lines.append(f"  do: set(payload = ${req.param_name})")
            lines.append("  produces: payload")
            lines.append("  gate: exists payload")
        elif idx == len(stages) - 1:
            if prev:
                lines.append(f"  gate: exists {prev}.exit")
                lines.append(f"  gate: {prev}.exit == 0")
        else:
            lines.append('  do: shell("true")')
            lines.append("  produces: exit, stdout, stderr")
            lines.append(f"  gate: {stage}.exit == 0")
        lines.append("}")
        lines.append("")
        prev = stage

    return "\n".join(lines).rstrip() + "\n"


def _repair_source(src: str, errors: list) -> str:
    """Apply one conservative repair pass from typecheck errors."""
    text = src
    for err in errors:
        msg = str(err)
        if "unknown ref" in msg and "in scope:" in msg:
            match = re.search(r"unknown ref '([A-Za-z_][A-Za-z0-9_]*)'", msg)
            if not match:
                continue
            ref = match.group(1)
            block = re.search(
                rf"(component {ref} \{{[^}}]*)(gate:)",
                text,
                re.DOTALL,
            )
            if block:
                text = text.replace(
                    block.group(0),
                    block.group(1) + "produces: exit, stdout, stderr\n  " + block.group(2),
                    1,
                )
        if "has no produces: fields" in msg:
            match = re.search(r"unknown field '([A-Za-z_][A-Za-z0-9_]*)'", msg)
            if not match:
                continue
            comp = match.group(1)
            block = re.search(rf"(component {comp} \{{[^}}]*do: shell\([^)]+\))", text, re.DOTALL)
            if block and "produces:" not in block.group(1):
                text = text.replace(
                    block.group(1),
                    block.group(1) + "\n  produces: exit, stdout, stderr",
                    1,
                )
    return text


def emit_with_repair(
    req: EmitRequest,
    *,
    source: str = "emitted.af",
    max_passes: int = 4,
) -> tuple[str, list[str]]:
    """Emit `.af` source and repair until it typechecks or passes exhaust."""
    src = emit_program(req)
    notes: list[str] = []
    for attempt in range(max_passes):
        program = parse_text(src, source=source)
        errors = typecheck_program(program)
        if not errors:
            notes.append(f"ok after {attempt} repair pass(es)" if attempt else "ok on first emit")
            return src, notes
        notes.append(f"pass {attempt + 1}: {len(errors)} type error(s)")
        repaired = _repair_source(src, errors)
        if repaired == src:
            notes.append("repair stalled — manual fix required")
            break
        src = repaired
    return src, notes
