"""Export a :class:`Spec` into formats coding agents and humans consume.

- ``to_agents_md``  -> an ``AGENTS.md`` the agent loads as project context.
- ``to_markdown``   -> a readable component/flow reference.
- ``to_mermaid``    -> a Mermaid flowchart of the dependency/flow graph.

These are the "in demand" artifacts: turning a parsed spec into something a
coding agent (Cursor, Claude Code, etc.) can actually read at the top of a repo.
"""

from __future__ import annotations

import re

from .schema import Spec


def _by_kind(spec: Spec) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for name in sorted(spec.components):
        grouped.setdefault(spec.components[name].kind, []).append(name)
    return dict(sorted(grouped.items()))


def to_agents_md(spec: Spec, title: str = "Project") -> str:
    """Render an AGENTS.md-style context file from the spec."""
    lines: list[str] = []
    lines.append(f"# {title} — agent context")
    lines.append("")
    lines.append(
        "This file is generated from the system spec. It tells coding agents how "
        "the components fit together and how to verify their work. Treat the "
        "**Verification** bullets as the acceptance bar for each component."
    )
    lines.append("")
    lines.append(
        f"_Spec contains **{len(spec.components)} components** and "
        f"**{len(spec.flows)} flows**._"
    )
    lines.append("")

    lines.append("## How to work in this codebase")
    lines.append("")
    lines.append("- Implement one component at a time against its declared contract.")
    lines.append("- A component is done only when all of its Verification bullets hold.")
    lines.append("- Respect dependencies: build a component's `depends_on` first.")
    lines.append("- Prefer the flows below as end-to-end execution paths.")
    lines.append("")

    lines.append("## Components")
    lines.append("")
    for kind, names in _by_kind(spec).items():
        lines.append(f"### {kind}")
        lines.append("")
        for name in names:
            comp = spec.components[name]
            lines.append(f"- **`{name}`** — {comp.responsibility or 'no description'}")
            if comp.depends_on:
                lines.append(f"  - Depends on: {', '.join(f'`{d}`' for d in comp.depends_on)}")
            if comp.outputs:
                lines.append(f"  - Produces: {', '.join(f'`{o}`' for o in comp.outputs)}")
            if comp.verify:
                lines.append("  - Verification:")
                for check in comp.verify:
                    lines.append(f"    - {check}")
        lines.append("")

    lines.append("## Flows")
    lines.append("")
    for flow in spec.flows:
        lines.append(f"- `{flow.name}`: {' → '.join(flow.stages)}")
    lines.append("")
    return "\n".join(lines)


def to_markdown(spec: Spec, title: str = "System spec") -> str:
    """Render a compact reference document."""
    lines = [f"# {title}", ""]
    lines.append(f"- Components: {len(spec.components)}")
    lines.append(f"- Flows: {len(spec.flows)}")
    lines.append("")
    lines.append("## Components")
    lines.append("")
    lines.append("| Component | Kind | Depends on | Verify checks |")
    lines.append("| --- | --- | --- | --- |")
    for name in sorted(spec.components):
        comp = spec.components[name]
        deps = ", ".join(comp.depends_on) or "—"
        lines.append(f"| `{name}` | {comp.kind} | {deps} | {len(comp.verify)} |")
    lines.append("")
    lines.append("## Flows")
    lines.append("")
    for flow in spec.flows:
        lines.append(f"- **{flow.name}**: {' → '.join(flow.stages)}")
    lines.append("")
    return "\n".join(lines)


def _mermaid_id(name: str) -> str:
    """Mermaid node ids must be identifier-safe."""
    return re.sub(r"[^0-9A-Za-z_]", "_", name)


def to_mermaid(spec: Spec, source: str = "flows", max_edges: int = 400) -> str:
    """Render a Mermaid flowchart.

    Args:
        source: ``"flows"`` to draw flow edges, ``"deps"`` to draw the
            ``depends_on`` graph.
        max_edges: safety cap so huge specs stay renderable.
    """
    edges: list[tuple[str, str]] = []
    labels: dict[str, str] = {}

    if source == "deps":
        for name, comp in spec.components.items():
            labels[name] = name
            for upstream in comp.depends_on:
                if upstream in spec.components:
                    labels[upstream] = upstream
                    edges.append((upstream, name))
    else:
        for flow in spec.flows:
            for stage in flow.stages:
                labels.setdefault(stage, stage)
            edges.extend(flow.edges)

    # De-duplicate edges while preserving order.
    seen: set[tuple[str, str]] = set()
    unique_edges: list[tuple[str, str]] = []
    for edge in edges:
        if edge not in seen:
            seen.add(edge)
            unique_edges.append(edge)
    truncated = len(unique_edges) > max_edges
    unique_edges = unique_edges[:max_edges]

    lines = ["```mermaid", "flowchart LR"]
    drawn_nodes: set[str] = set()
    for src, dst in unique_edges:
        for node in (src, dst):
            if node not in drawn_nodes:
                drawn_nodes.add(node)
                lines.append(f'    {_mermaid_id(node)}["{node}"]')
        lines.append(f"    {_mermaid_id(src)} --> {_mermaid_id(dst)}")
    if truncated:
        lines.append(f"    %% truncated to {max_edges} edges")
    lines.append("```")
    return "\n".join(lines)
