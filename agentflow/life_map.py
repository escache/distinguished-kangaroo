"""Parse life-framework integrated system maps → `.af` directing definitions.

Supports two map dialects:

**Integrated map** (relay lines):
    ├── BUFFER_VERIFY_SEQUENCE (Line 4)
    │   └── [Verification Relay] Relay check of sequence buffer integrity

**Blueprint map** (inline checks + implementation steps):
    ├── BEGIN_GATEWAY_ZERO_TRANSFER [Check: Gateway Transfer Initiated?]
    │   ├── Validate connectivity to primary gateway nodes
    │   └── Log transfer initiation and success status
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .af_ast import AfComponent, AfFlow, AfProgram, GateExpr, SourceSpan

_BRANCH = r"[├└]──"
_BRANCH_CONTENT_RE = re.compile(rf"^[│├└\s]*{_BRANCH}\s+(.+?)\s*$")
_COMPONENT_RE = re.compile(
    rf"^[│├└\s]*{_BRANCH}\s+([A-Za-z0-9_]+)\s*(?:\(Line\s*(\d+)\))?\s*$"
)
_RELAY_RE = re.compile(
    rf"^[│├└\s]*{_BRANCH}\s+\[(Check|Balance|Verification Relay|Verification)\]\s*(.+)\s*$",
    re.IGNORECASE,
)
_SECTION_RE = re.compile(
    rf"^[│├└\s]*{_BRANCH}\s+(\d+)\.\s+(.+?)(?:\s+\[(?:Check|Balance|Verification Relay|Verification):[^\]]+\])?\s*$",
    re.IGNORECASE,
)
_INLINE_RELAY_RE = re.compile(
    r"^(.+?)\s+\[(Check|Balance|Verification Relay|Verification):\s*(.+?)\]\s*$",
    re.IGNORECASE,
)
_FLOW_RE = re.compile(
    r"([A-Za-z0-9_]+(?:\s*(?:→|->)\s*[A-Za-z0-9_]+)+)"
)
_CANONICAL_NAME_RE = re.compile(r"^[A-Z][A-Za-z0-9_]*$")

_RELAY_NORMALIZE = {
    "check": "check",
    "balance": "balance",
    "verification": "verification",
    "verification relay": "verification_relay",
}


@dataclass
class MapEntry:
    name: str
    relay: str
    description: str
    section: str = ""
    source_line: int = 0
    lineno: int = 0
    parent: str = ""
    steps: list[str] = field(default_factory=list)


@dataclass
class MapFlow:
    name: str
    stages: list[str]
    relay_note: str = ""
    section: str = ""
    lineno: int = 0


@dataclass
class SystemMap:
    title: str = ""
    sections: list[str] = field(default_factory=list)
    entries: list[MapEntry] = field(default_factory=list)
    flows: list[MapFlow] = field(default_factory=list)
    dialect: str = "integrated"


def _normalize_relay(raw: str) -> str:
    return _RELAY_NORMALIZE.get(raw.strip().lower(), "check")


def _slug(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return text or "section"


def _tree_depth(line: str) -> int:
    match = re.search(r"[├└]──", line)
    if not match:
        return 0
    return match.start() // 4


def _component_name(label: str, seen: set[str]) -> str:
    label = label.strip()
    section_num = re.match(r"^(\d+)\.\s+(.+)$", label)
    if section_num:
        name = f"SECTION_{section_num.group(1)}_{_slug(section_num.group(2)).upper()}"
    elif _CANONICAL_NAME_RE.match(label) and "_" in label:
        name = label
    else:
        name = _slug(label).upper()
    base = name
    n = 2
    while name in seen:
        name = f"{base}_{n}"
        n += 1
    seen.add(name)
    return name


def _detect_dialect(text: str) -> str:
    if re.search(
        r"\[(?:Check|Balance|Verification Relay|Verification):",
        text,
        re.IGNORECASE,
    ):
        return "blueprint"
    return "integrated"


def parse_map_text(text: str, *, source: str = "") -> SystemMap:
    """Parse an integrated system map or comprehensive blueprint document."""
    dialect = _detect_dialect(text)
    if dialect == "blueprint":
        return _parse_blueprint_map(text, source=source)
    return _parse_integrated_map(text, source=source)


def _parse_integrated_map(text: str, *, source: str = "") -> SystemMap:
    """Parse relay-line integrated system maps."""
    system = SystemMap(dialect="integrated")
    current_section = ""
    pending: MapEntry | None = None

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if not line.strip():
            continue
        if lineno == 1 and not line.startswith(("│", "├", "Complete")):
            system.title = line.strip()
            continue
        if line.strip().startswith("Complete Integrated"):
            system.title = line.strip()
            continue

        section_match = _SECTION_RE.match(line)
        if section_match:
            num, title = section_match.group(1), section_match.group(2).strip()
            current_section = f"{num}. {title}"
            if current_section not in system.sections:
                system.sections.append(current_section)
            continue

        comp_match = _COMPONENT_RE.match(line)
        if comp_match:
            if pending is not None:
                system.entries.append(pending)
            name = comp_match.group(1)
            line_no = int(comp_match.group(2)) if comp_match.group(2) else 0
            pending = MapEntry(
                name=name,
                relay="check",
                description=name.replace("_", " ").title(),
                section=current_section,
                source_line=line_no,
                lineno=lineno,
            )
            continue

        relay_match = _RELAY_RE.match(line)
        if relay_match and pending is not None:
            pending.relay = _normalize_relay(relay_match.group(1))
            pending.description = relay_match.group(2).strip()
            system.entries.append(pending)
            pending = None
            continue

        if "→" in line or "->" in line:
            for flow_match in _FLOW_RE.finditer(line.replace("->", "→")):
                chain = flow_match.group(1).replace("→", "->")
                stages = [s.strip() for s in chain.split("->") if s.strip()]
                if len(stages) >= 2:
                    flow_name = "flow_" + "_".join(_slug(s) for s in stages[:3])[:48]
                    note = ""
                    relay_on_line = _RELAY_RE.search(line)
                    if relay_on_line:
                        note = relay_on_line.group(2).strip()
                    system.flows.append(
                        MapFlow(
                            name=flow_name,
                            stages=stages,
                            relay_note=note,
                            section=current_section,
                            lineno=lineno,
                        )
                    )
            solo_match = re.search(
                rf"{_BRANCH}\s+(SYSTEM_VERIFY_COMPLETE|INTEGRATION_MASTER_CONTROL)\b",
                line,
            )
            if solo_match:
                name = solo_match.group(1)
                if not any(e.name == name for e in system.entries):
                    system.entries.append(
                        MapEntry(
                            name=name,
                            relay="verification",
                            description=f"Final {name.replace('_', ' ').lower()}",
                            section=current_section,
                            lineno=lineno,
                        )
                    )

    if pending is not None:
        system.entries.append(pending)

    return system


def _parse_blueprint_map(text: str, *, source: str = "") -> SystemMap:
    """Parse comprehensive blueprint maps with inline [Check: ...] tags."""
    system = SystemMap(dialect="blueprint")
    current_section = ""
    seen_names: set[str] = set()
    check_stack: list[tuple[int, str]] = []
    entries_by_name: dict[str, MapEntry] = {}

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if not line.strip():
            continue
        if lineno == 1 and not line.startswith(("│", "├", "└")):
            system.title = line.strip()
            continue

        branch = _BRANCH_CONTENT_RE.match(line)
        if not branch:
            continue
        content = branch.group(1).strip()
        depth = _tree_depth(line)

        section_match = re.match(
            r"^(\d+)\.\s+(.+?)(?:\s+\[(?:Check|Balance|Verification Relay|Verification):[^\]]+\])?\s*$",
            content,
            re.IGNORECASE,
        )
        if section_match:
            num, title = section_match.group(1), section_match.group(2).strip()
            current_section = f"{num}. {title}"
            if current_section not in system.sections:
                system.sections.append(current_section)
            check_stack = []
            inline = _INLINE_RELAY_RE.match(content)
            if inline:
                _append_blueprint_entry(
                    system,
                    entries_by_name,
                    seen_names,
                    check_stack,
                    depth,
                    inline.group(1).strip(),
                    _normalize_relay(inline.group(2)),
                    inline.group(3).strip(),
                    current_section,
                    lineno,
                )
            continue

        inline = _INLINE_RELAY_RE.match(content)
        if inline:
            _append_blueprint_entry(
                system,
                entries_by_name,
                seen_names,
                check_stack,
                depth,
                inline.group(1).strip(),
                _normalize_relay(inline.group(2)),
                inline.group(3).strip(),
                current_section,
                lineno,
            )
            continue

        # Implementation sub-step under nearest check ancestor
        while check_stack and check_stack[-1][0] >= depth:
            check_stack.pop()
        if check_stack:
            parent_name = check_stack[-1][1]
            parent = entries_by_name.get(parent_name)
            if parent is not None:
                parent.steps.append(content)

    _build_blueprint_flows(system)
    return system


def _append_blueprint_entry(
    system: SystemMap,
    entries_by_name: dict[str, MapEntry],
    seen_names: set[str],
    check_stack: list[tuple[int, str]],
    depth: int,
    label: str,
    relay: str,
    description: str,
    section: str,
    lineno: int,
) -> None:
    while check_stack and check_stack[-1][0] >= depth:
        check_stack.pop()
    parent = check_stack[-1][1] if check_stack else ""
    name = _component_name(label, seen_names)
    entry = MapEntry(
        name=name,
        relay=relay,
        description=description,
        section=section,
        lineno=lineno,
        parent=parent,
    )
    system.entries.append(entry)
    entries_by_name[name] = entry
    check_stack.append((depth, name))


def _build_blueprint_flows(system: SystemMap) -> None:
    """Emit one ordered flow per numbered section from its check nodes."""
    by_section: dict[str, list[str]] = {}
    for entry in system.entries:
        if entry.section:
            by_section.setdefault(entry.section, []).append(entry.name)

    for section, stages in by_section.items():
        if len(stages) < 2:
            continue
        flow_name = "flow_" + _slug(section)[:48]
        system.flows.append(
            MapFlow(
                name=flow_name,
                stages=stages,
                relay_note=f"Section flow for {section}",
                section=section,
                lineno=0,
            )
        )

    # Cross-framework path linking canonical init components when present
    cross = [
        name
        for name in (
            "BEGIN_GATEWAY_ZERO_TRANSFER",
            "CRYPTO_UNIFORM_NET_ENABLE",
            "ZERO_ENCRYPT_WAIT_HASH",
            "INIT_87_SECURE_FORWARD",
            "INIT_8Z_MEMORY_BUFFER",
        )
        if any(e.name == name for e in system.entries)
    ]
    if len(cross) >= 2:
        system.flows.append(
            MapFlow(
                name="flow_init_security_memory_bootstrap",
                stages=cross,
                relay_note="Bootstrap path across initialization checkpoints",
                section="1. Initialization Framework",
                lineno=0,
            )
        )


def _gates_for_entry(entry: MapEntry, prev: str | None) -> list[str]:
    gates = [f"{entry.name}.exit == 0"]
    if entry.relay == "check":
        gates.append(f'{entry.name}.stdout contains "[{entry.name}]"')
    elif entry.relay == "balance" and prev:
        gates.append(f"exists {prev}.exit")
        gates.append(f"{entry.name}.exit == {prev}.exit")
    elif entry.relay in ("verification", "verification_relay"):
        if prev:
            gates.append(f"exists {prev}.exit")
        gates.append(f"exists {entry.name}.exit")
    return gates


def _depends_for_entry(entry: MapEntry, prev: str | None) -> list[str]:
    if entry.parent:
        return [entry.parent]
    if entry.relay in ("balance", "verification", "verification_relay") and prev:
        return [prev]
    return []


def _shell_safe(text: str) -> str:
    return text.replace("'", "").replace('"', "")


def _shell_do(entry: MapEntry) -> str:
    detail = _shell_safe(entry.description)
    if entry.steps:
        steps = " | ".join(_shell_safe(s) for s in entry.steps[:6])
        body = f"[{entry.name}] {detail} :: {steps}"
    else:
        body = f"[{entry.name}] {detail}"
    return f'shell("echo \'{body}\' && true")'


def emit_af_program(system: SystemMap) -> AfProgram:
    """Emit an AfProgram with components, gates, and integration flows."""
    program = AfProgram()
    seen_flow_names: set[str] = set()

    for entry in system.entries:
        comp = AfComponent(
            name=entry.name,
            responsibility=entry.description,
            relay=entry.relay,
            section=entry.section,
            span=SourceSpan(entry.lineno),
            do=_shell_do(entry),
            produces=["exit", "stdout", "stderr"],
        )
        program.components[entry.name] = comp

    stage_deps: dict[str, str | None] = {}
    for flow in system.flows:
        prev: str | None = None
        for stage in flow.stages:
            stage_deps[stage] = prev
            prev = stage

    for entry in system.entries:
        flow_prev = stage_deps.get(entry.name)
        parent_prev = entry.parent or None
        prev = parent_prev or flow_prev
        comp = program.components[entry.name]
        comp.depends_on = _depends_for_entry(entry, flow_prev)
        for expr in _gates_for_entry(entry, prev):
            comp.gates.append(GateExpr(expr=expr, span=comp.span))

    for flow in system.flows:
        name = flow.name
        base = name
        n = 2
        while name in seen_flow_names:
            name = f"{base}_{n}"
            n += 1
        seen_flow_names.add(name)
        program.add_flow(
            AfFlow(name=name, stages=list(flow.stages), span=SourceSpan(flow.lineno))
        )

    return program


def emit_af_text(system: SystemMap) -> str:
    """Render `.af` source from a parsed system map."""
    program = emit_af_program(system)
    lines: list[str] = [
        f"# Generated from {system.dialect} system map",
        f"# {system.title or 'Life Framework Integrated System'}",
        "",
    ]

    by_section: dict[str, list[AfComponent]] = {}
    for comp in program.components.values():
        by_section.setdefault(comp.section or "ungrouped", []).append(comp)

    for section in system.sections + ["ungrouped"]:
        comps = by_section.get(section, [])
        if not comps:
            continue
        lines.append(f"# --- {section} ---")
        lines.append("")
        for comp in comps:
            lines.append(f"component {comp.name} {{")
            lines.append(f'  responsibility: "{comp.responsibility}"')
            if comp.section:
                lines.append(f'  section: "{comp.section}"')
            if comp.relay:
                lines.append(f"  relay: {comp.relay}")
            if comp.depends_on:
                lines.append(f"  depends_on: {', '.join(comp.depends_on)}")
            lines.append(f"  do: {comp.do}")
            lines.append("  produces: exit, stdout, stderr")
            for gate in comp.gates:
                lines.append(f"  gate: {gate.expr}")
            lines.append("}")
            lines.append("")

    if program.flows:
        lines.append("# --- End-to-end integration flows ---")
        lines.append("")
        for flow in program.flows:
            lines.append(f"flow {flow.name} {{")
            lines.append(f"  {' -> '.join(flow.stages)}")
            lines.append("}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def compile_map_file(path: str | Path, *, output: str | Path | None = None) -> str:
    """Parse a `.map` file and optionally write generated `.af` source."""
    path = Path(path)
    system = parse_map_text(path.read_text(encoding="utf-8"), source=str(path))
    text = emit_af_text(system)
    if output:
        out = Path(output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return text


def map_to_program(path: str | Path) -> AfProgram:
    path = Path(path)
    system = parse_map_text(path.read_text(encoding="utf-8"), source=str(path))
    return emit_af_program(system)
