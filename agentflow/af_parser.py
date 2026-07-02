"""Parser for the AgentFlow language (``.af`` files)."""

from __future__ import annotations

import re
from pathlib import Path

from .af_ast import AfComponent, AfFlow, AfProgram, FlowParam, GateExpr, SourceSpan

_BLOCK_START = re.compile(
    r"^(component|flow)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(([^)]*)\))?\s*\{\s*$"
)
_INLINE_BLOCK = re.compile(
    r"^(component|flow)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(([^)]*)\))?\s*\{\s*(.+?)\s*\}\s*$"
)
_BLOCK_END = re.compile(r"^\}\s*$")
_FLOW_ARROW = re.compile(r"\s*->\s*")
_KEY_VALUE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$")
_PARAM_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)(?:\s*=\s*(.+))?\s*$"
)
_IMPORT_RE = re.compile(r'^import\s+"([^"]+)"\s*$')


def _split_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _parse_stages(line: str) -> list[str]:
    return [s.strip() for s in _FLOW_ARROW.split(line.strip()) if s.strip()]


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value


def _parse_flow_params(raw: str | None, lineno: int) -> list[FlowParam]:
    if not raw or not raw.strip():
        return []
    params: list[FlowParam] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        match = _PARAM_RE.match(part)
        if not match:
            raise ValueError(f"invalid flow parameter {part!r} (use name: type or name: type = default)")
        default_raw = match.group(3)
        default_value = _strip_quotes(default_raw.strip()) if default_raw else None
        params.append(
            FlowParam(
                name=match.group(1),
                type_name=match.group(2),
                default_value=default_value,
                span=SourceSpan(lineno),
            )
        )
    return params


def _merge_program(base: AfProgram, imported: AfProgram) -> None:
    for name, comp in imported.components.items():
        if name in base.components:
            raise ValueError(f"duplicate component {name!r} from import")
        base.components[name] = comp
    for flow in imported.flows:
        base.add_flow(flow)


def _load_import(path: Path, seen: set[str]) -> AfProgram:
    resolved = str(path.resolve())
    if resolved in seen:
        raise ValueError(f"import cycle at {path}")
    seen.add(resolved)
    imports: list[str] = []
    with open(path, "r", encoding="utf-8") as handle:
        program = parse_text(handle.read(), source=str(path), _imports=imports)
    base_dir = path.parent
    for rel in imports:
        child = _load_import((base_dir / rel).resolve(), seen)
        _merge_program(program, child)
    return program


def parse_text(
    text: str, *, source: str = "", _imports: list[str] | None = None
) -> AfProgram:
    program = AfProgram(source=source)
    imports = _imports if _imports is not None else []
    block_kind: str | None = None
    block_name: str | None = None
    block_start = 0
    current_comp: AfComponent | None = None
    current_flow: AfFlow | None = None

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        imp = _IMPORT_RE.match(line)
        if imp:
            imports.append(imp.group(1))
            continue

        inline = _INLINE_BLOCK.match(line)
        if inline:
            kind, name, params_raw, body = (
                inline.group(1),
                inline.group(2),
                inline.group(3),
                inline.group(4).strip(),
            )
            if kind == "component":
                if name in program.components:
                    raise ValueError(f"{source}:{lineno}: duplicate component {name!r}")
                comp = AfComponent(name=name, span=SourceSpan(lineno))
                kv = _KEY_VALUE.match(body)
                if not kv:
                    raise ValueError(f"{source}:{lineno}: expected key: value in component body")
                key, value = kv.group(1), kv.group(2).strip()
                if key != "responsibility":
                    raise ValueError(
                        f"{source}:{lineno}: inline component only supports responsibility"
                    )
                comp.responsibility = _strip_quotes(value)
                program.components[comp.name] = comp
            else:
                if "->" not in body:
                    raise ValueError(f"{source}:{lineno}: flow body must be 'a -> b -> c'")
                stages = _parse_stages(body)
                if len(stages) < 2:
                    raise ValueError(f"{source}:{lineno}: flow needs at least two stages")
                flow = AfFlow(
                    name=name,
                    params=_parse_flow_params(params_raw, lineno),
                    stages=stages,
                    span=SourceSpan(lineno),
                )
                program.add_flow(flow)
            continue

        start = _BLOCK_START.match(line)
        if start:
            if block_kind is not None:
                raise ValueError(f"{source}:{lineno}: nested block not allowed")
            block_kind, block_name = start.group(1), start.group(2)
            block_start = lineno
            if block_kind == "component":
                if block_name in program.components:
                    raise ValueError(f"{source}:{lineno}: duplicate component {block_name!r}")
                current_comp = AfComponent(name=block_name, span=SourceSpan(lineno))
            else:
                current_flow = AfFlow(
                    name=block_name,
                    params=_parse_flow_params(start.group(3), lineno),
                    span=SourceSpan(lineno),
                )
            continue

        if _BLOCK_END.match(line):
            if block_kind is None:
                raise ValueError(f"{source}:{lineno}: unexpected '}}'")
            if block_kind == "component" and current_comp is not None:
                program.components[current_comp.name] = current_comp
            elif block_kind == "flow" and current_flow is not None:
                if not current_flow.stages:
                    raise ValueError(
                        f"{source}:{block_start}: flow {block_name!r} has no stages "
                        "(use: a -> b -> c)"
                    )
                program.add_flow(current_flow)
            block_kind = block_name = None
            current_comp = current_flow = None
            continue

        if block_kind is None:
            raise ValueError(f"{source}:{lineno}: expected component/flow block, got {line!r}")

        if block_kind == "flow":
            if current_flow is None:
                raise ValueError(f"{source}:{lineno}: internal error (no flow)")
            if "->" in line:
                stages = _parse_stages(line)
                if len(stages) < 2:
                    raise ValueError(f"{source}:{lineno}: flow needs at least two stages")
                current_flow.stages = stages
            else:
                kv = _KEY_VALUE.match(line)
                if kv and kv.group(1) == "stages":
                    stages = _parse_stages(kv.group(2))
                    if len(stages) < 2:
                        raise ValueError(f"{source}:{lineno}: flow needs at least two stages")
                    current_flow.stages = stages
                else:
                    raise ValueError(f"{source}:{lineno}: flow body must be 'a -> b -> c'")
            continue

        if current_comp is None:
            raise ValueError(f"{source}:{lineno}: internal error (no component)")
        if _BLOCK_START.match(line):
            raise ValueError(f"{source}:{lineno}: nested block not allowed")
        kv = _KEY_VALUE.match(line)
        if not kv:
            raise ValueError(f"{source}:{lineno}: expected key: value, got {line!r}")
        key, value = kv.group(1), kv.group(2).strip()
        if key == "responsibility":
            current_comp.responsibility = _strip_quotes(value)
        elif key == "depends_on":
            current_comp.depends_on = _split_list(value)
        elif key == "verify":
            current_comp.verify.append(_strip_quotes(value))
        elif key == "do":
            current_comp.do = value
        elif key == "gate":
            current_comp.gates.append(GateExpr(expr=value.strip(), span=SourceSpan(lineno)))
        elif key == "produces":
            current_comp.produces = _split_list(value)
        elif key == "policy":
            current_comp.policies.extend(_split_list(_strip_quotes(value)))
        elif key == "approve":
            current_comp.approve = _strip_quotes(value)
        elif key == "relay":
            current_comp.relay = _strip_quotes(value)
        elif key == "section":
            current_comp.section = _strip_quotes(value)
        else:
            raise ValueError(f"{source}:{lineno}: unknown component field {key!r}")

    if block_kind is not None:
        raise ValueError(f"{source}: unclosed {block_kind} {block_name!r}")
    return program


def parse_file(path: str) -> AfProgram:
    program = _load_import(Path(path), set())
    problems = program.validate()
    if problems:
        raise ValueError("invalid program: " + "; ".join(problems))
    return program
