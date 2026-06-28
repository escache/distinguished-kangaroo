"""Generate a process function for *every* stage and action in a spec.

This closes the gap identified earlier: a spec mixes first-class components
(``BUFFER_VERIFY_SEQUENCE``) with bare conceptual actions/verbs (``INSTALL``,
``AUDIT``, ``Audit``, ``Audits``). :func:`build_catalog` unions and normalizes all
of them into a single, de-duplicated catalog where each entry maps to exactly one
process. From there:

- :func:`generate_registry` builds an in-memory :class:`ProcessRegistry` of
  runnable process functions (used directly by the harness), and
- :func:`write_package` emits an editable Python package (one module per kind plus
  a ``REGISTRY``) so humans/agents can fill in real behavior.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from .context import ProcessResult, RunContext
from .registry import ProcessFn, ProcessRegistry
from .schema import Spec


@dataclass
class CatalogEntry:
    """One canonical action with everything needed to generate its process."""

    name: str  # canonical, UPPER_SNAKE or UPPER word
    kind: str
    responsibility: str
    depends_on: list[str] = field(default_factory=list)
    verify: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    is_component: bool = False

    @property
    def func_name(self) -> str:
        slug = re.sub(r"[^0-9a-zA-Z]+", "_", self.name).strip("_").lower()
        if not slug:
            slug = "action"
        if slug[0].isdigit():
            slug = f"a_{slug}"
        return slug


def _all_stage_names(spec: Spec) -> set[str]:
    names: set[str] = set(spec.components)
    for flow in spec.flows:
        names.update(flow.stages)
    return names


def _canonical_map(names: set[str]) -> dict[str, str]:
    """Map each spelling to a canonical UPPER name.

    Collapses case differences (``Audit`` -> ``AUDIT``) and trailing-plural
    variants when the singular also exists (``AUDITS`` -> ``AUDIT``).
    """
    upper_set = {n.upper() for n in names}
    mapping: dict[str, str] = {}
    for name in names:
        upper = name.upper()
        canonical = upper
        if upper.endswith("S") and len(upper) > 3 and upper[:-1] in upper_set:
            canonical = upper[:-1]
        mapping[name] = canonical
    return mapping


def _kind_for(canonical: str, component_kind: str | None) -> str:
    if component_kind:
        return component_kind
    head = canonical.split("_", 1)[0].lower()
    return head or "action"


def _humanize(name: str) -> str:
    words = [w for w in name.replace("_", " ").split() if w]
    return " ".join(w.capitalize() for w in words)


def build_catalog(spec: Spec) -> list[CatalogEntry]:
    """Return one :class:`CatalogEntry` per canonical action, sorted by name."""
    names = _all_stage_names(spec)
    canonical = _canonical_map(names)

    # Group original spellings by their canonical name.
    groups: dict[str, list[str]] = {}
    for original, canon in canonical.items():
        groups.setdefault(canon, []).append(original)

    entries: list[CatalogEntry] = []
    for canon, members in sorted(groups.items()):
        component_members = [m for m in members if m in spec.components]
        component = spec.components[component_members[0]] if component_members else None

        depends: list[str] = []
        verify: list[str] = []
        for member in component_members:
            comp = spec.components[member]
            for dep in comp.depends_on:
                depends.append(canonical.get(dep, dep.upper()))
            verify.extend(comp.verify)

        responsibility = (
            component.responsibility if component and component.responsibility else _humanize(canon)
        )
        entries.append(
            CatalogEntry(
                name=canon,
                kind=_kind_for(canon, component.kind if component else None),
                responsibility=responsibility,
                depends_on=_dedupe([d for d in depends if d != canon]),
                verify=_dedupe(verify),
                aliases=sorted(set(members)),
                is_component=component is not None,
            )
        )
    return entries


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _make_process(entry: CatalogEntry, strict_dependencies: bool) -> ProcessFn:
    name = entry.name
    kind = entry.kind
    deps = list(entry.depends_on)

    def process(ctx: RunContext) -> ProcessResult:
        logs = [f"executing {name} ({kind})"]
        missing = [d for d in deps if d not in ctx.completed]
        if strict_dependencies and missing:
            return ProcessResult(
                action=name,
                ok=False,
                error=f"unmet dependencies: {', '.join(missing)}",
                logs=logs,
            )
        if missing:
            logs.append(f"note: dependencies not yet completed: {', '.join(missing)}")
        ctx.set(f"{name}.done", True)
        return ProcessResult(
            action=name,
            ok=True,
            output={"action": name, "kind": kind, "depends_on": deps},
            logs=logs,
        )

    process.__name__ = entry.func_name
    process.__doc__ = _docstring(entry)
    return process


def generate_registry(spec: Spec, strict_dependencies: bool = False) -> ProcessRegistry:
    """Build an in-memory registry with one runnable process per action."""
    registry = ProcessRegistry()
    for entry in build_catalog(spec):
        aliases = tuple(a for a in entry.aliases if a != entry.name)
        registry.register(entry.name, _make_process(entry, strict_dependencies), aliases=aliases)
    return registry


def _docstring(entry: CatalogEntry) -> str:
    lines = [entry.responsibility or entry.name, ""]
    lines.append(f"Kind: {entry.kind}")
    if entry.depends_on:
        lines.append(f"Depends on: {', '.join(entry.depends_on)}")
    if entry.aliases and entry.aliases != [entry.name]:
        lines.append(f"Aliases: {', '.join(entry.aliases)}")
    if entry.verify:
        lines.append("Verification:")
        lines.extend(f"  - {check}" for check in entry.verify)
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# On-disk package generation
# --------------------------------------------------------------------------- #

_MODULE_HEADER = '''"""Generated process functions for kind: {kind}.

Edit the bodies to implement real behavior. Each function receives a shared
``RunContext`` and returns a ``ProcessResult``.
"""

from __future__ import annotations

from agentflow.context import ProcessResult, RunContext

'''

_FUNC_TEMPLATE = '''
def {func}(ctx: RunContext) -> ProcessResult:
    """{doc}"""
    logs = ["executing {name} ({kind})"]
    # TODO: implement {name}. Dependencies: {deps}
    ctx.set("{name}.done", True)
    return ProcessResult(action="{name}", ok=True, output={{"action": "{name}"}}, logs=logs)
'''


def _indent_doc(doc: str) -> str:
    # Keep the docstring readable inside the generated function.
    return doc.replace("\\", "\\\\").replace('"""', "'''")


def write_package(spec: Spec, out_dir: str, package_name: str = "processes") -> dict:
    """Write an editable Python package with a process function per action.

    Returns a summary dict with the file list and counts.
    """
    catalog = build_catalog(spec)
    pkg_dir = os.path.join(out_dir, package_name)
    os.makedirs(pkg_dir, exist_ok=True)

    by_kind: dict[str, list[CatalogEntry]] = {}
    for entry in catalog:
        by_kind.setdefault(entry.kind, []).append(entry)

    files: list[str] = []
    module_for_func: list[tuple[str, str, list[str]]] = []  # (module, func, aliases)

    for kind, entries in sorted(by_kind.items()):
        module_name = re.sub(r"[^0-9a-zA-Z]+", "_", kind).strip("_").lower() or "misc"
        module_path = os.path.join(pkg_dir, f"{module_name}.py")
        parts = [_MODULE_HEADER.format(kind=kind)]
        for entry in entries:
            parts.append(
                _FUNC_TEMPLATE.format(
                    func=entry.func_name,
                    doc=_indent_doc(_docstring(entry)),
                    name=entry.name,
                    kind=entry.kind,
                    deps=", ".join(entry.depends_on) or "none",
                )
            )
            module_for_func.append((module_name, entry.func_name, entry.aliases))
        with open(module_path, "w", encoding="utf-8") as handle:
            handle.write("".join(parts))
        files.append(module_path)

    init_path = os.path.join(pkg_dir, "__init__.py")
    init_lines = [
        '"""Generated process package. REGISTRY maps every action name to a process."""',
        "",
    ]
    seen_modules: set[str] = set()
    for module_name, _func, _aliases in module_for_func:
        if module_name not in seen_modules:
            seen_modules.add(module_name)
            init_lines.append(f"from . import {module_name}")
    init_lines.append("")
    init_lines.append("REGISTRY = {}")
    for module_name, func, aliases in module_for_func:
        for alias in aliases:
            init_lines.append(f"REGISTRY[{alias!r}] = {module_name}.{func}")
    init_lines.append("")
    with open(init_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(init_lines))
    files.append(init_path)

    return {
        "package": pkg_dir,
        "files": files,
        "modules": len(by_kind),
        "processes": len(catalog),
        "actions": sum(len(e.aliases) for e in catalog),
    }
