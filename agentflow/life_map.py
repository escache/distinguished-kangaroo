"""Parse life-framework integrated system maps → `.af` directing definitions.

Maps use the tree notation with per-component relay kinds:

    ├── BUFFER_VERIFY_SEQUENCE (Line 4)
    │   └── [Verification Relay] Relay check of sequence buffer integrity

Relay kinds standardize checks, balances, and verification relays as gate patterns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .af_ast import AfComponent, AfFlow, AfProgram, GateExpr, SourceSpan

_BRANCH = r"[├└]──"
_COMPONENT_RE = re.compile(
    rf"^[│├└\s]*{_BRANCH}\s+([A-Za-z0-9_]+)\s*(?:\(Line\s*(\d+)\))?\s*$"
)
_RELAY_RE = re.compile(
    rf"^[│├└\s]*{_BRANCH}\s+\[(Check|Balance|Verification Relay|Verification)\]\s*(.+)\s*$",
    re.IGNORECASE,
)
_SECTION_RE = re.compile(rf"^[│├└\s]*{_BRANCH}\s+(\d+)\.\s+(.+?)\s*$")
_FLOW_RE = re.compile(
    r"([A-Za-z0-9_]+(?:\s*(?:→|->)\s*[A-Za-z0-9_]+)+)"
)
_FLOW_NAME_RE = re.compile(r"^flow_([a-z0-9_]+)$")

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


def _normalize_relay(raw: str) -> str:
    return _RELAY_NORMALIZE.get(raw.strip().lower(), "check")


def _slug(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return text or "section"


def parse_map_text(text: str, *, source: str = "") -> SystemMap:
    """Parse an integrated system map document."""
    system = SystemMap()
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
            # Standalone integration nodes on same section
            solo_match = re.search(
                r"├──\s+(SYSTEM_VERIFY_COMPLETE|INTEGRATION_MASTER_CONTROL)\b",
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
    if entry.relay in ("balance", "verification", "verification_relay") and prev:
        return [prev]
    return []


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
            do=f'shell("echo \'[{entry.name}] {entry.description}\' && true")',
            produces=["exit", "stdout", "stderr"],
        )
        program.components[entry.name] = comp

    # Wire gates per integration flow order; also set depends_on within flows
    stage_deps: dict[str, str | None] = {}
    for flow in system.flows:
        prev: str | None = None
        for stage in flow.stages:
            stage_deps[stage] = prev
            prev = stage

    for entry in system.entries:
        prev = stage_deps.get(entry.name)
        comp = program.components[entry.name]
        comp.depends_on = _depends_for_entry(entry, prev)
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
        "# Generated from integrated system map",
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
