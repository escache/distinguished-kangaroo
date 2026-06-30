"""Graph analysis and linting over a :class:`Spec`.

Agents work best against a *clean* spec: no dangling references, a clear build
order, and visibility into orphaned or cyclic components. This module provides:

- ``dependency_graph`` -- adjacency (upstream -> downstream) from ``depends_on``.
- ``topological_order`` -- a safe build order (raises on cycles).
- ``find_cycles`` -- strongly-connected groups of size > 1 (or self-loops).
- ``lint`` -- a structured report of issues + stats for CI gating.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .schema import Spec


class CycleError(ValueError):
    """Raised when a topological order is requested for a cyclic graph."""

    def __init__(self, cycles: list[list[str]]) -> None:
        self.cycles = cycles
        joined = "; ".join(" -> ".join(c) for c in cycles)
        super().__init__(f"dependency cycle(s) detected: {joined}")


def dependency_graph(spec: Spec) -> dict[str, set[str]]:
    """Return ``{upstream: {downstream, ...}}`` edges from ``depends_on``.

    Only edges between *registered* components are included so the graph reflects
    real, resolvable dependencies.
    """
    graph: dict[str, set[str]] = {name: set() for name in spec.components}
    for name, comp in spec.components.items():
        for upstream in comp.depends_on:
            if upstream in spec.components:
                graph.setdefault(upstream, set()).add(name)
    return graph


def _indegrees(spec: Spec) -> dict[str, int]:
    indeg = {name: 0 for name in spec.components}
    for name, comp in spec.components.items():
        for upstream in comp.depends_on:
            if upstream in spec.components and upstream != name:
                indeg[name] += 1
    return indeg


def topological_order(spec: Spec) -> list[str]:
    """Kahn's algorithm. Raises :class:`CycleError` if the graph is cyclic.

    Ties are broken alphabetically so the order is deterministic.
    """
    graph = dependency_graph(spec)
    indeg = _indegrees(spec)
    ready = sorted(n for n, d in indeg.items() if d == 0)
    order: list[str] = []

    while ready:
        node = ready.pop(0)
        order.append(node)
        for downstream in sorted(graph.get(node, ())):
            if downstream == node:
                continue
            indeg[downstream] -= 1
            if indeg[downstream] == 0:
                # insert keeping the ready list sorted for determinism
                _insert_sorted(ready, downstream)

    if len(order) != len(spec.components):
        raise CycleError(find_cycles(spec))
    return order


def _insert_sorted(items: list[str], value: str) -> None:
    lo, hi = 0, len(items)
    while lo < hi:
        mid = (lo + hi) // 2
        if items[mid] < value:
            lo = mid + 1
        else:
            hi = mid
    items.insert(lo, value)


def find_cycles(spec: Spec) -> list[list[str]]:
    """Return cyclic component groups via Tarjan's SCC algorithm.

    A group is reported if it has more than one node, or a single node with a
    self-dependency.
    """
    graph = dependency_graph(spec)
    index_counter = [0]
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    result: list[list[str]] = []

    def strongconnect(node: str) -> None:
        indices[node] = index_counter[0]
        lowlink[node] = index_counter[0]
        index_counter[0] += 1
        stack.append(node)
        on_stack.add(node)

        for nxt in graph.get(node, ()):
            if nxt not in indices:
                strongconnect(nxt)
                lowlink[node] = min(lowlink[node], lowlink[nxt])
            elif nxt in on_stack:
                lowlink[node] = min(lowlink[node], indices[nxt])

        if lowlink[node] == indices[node]:
            component: list[str] = []
            while True:
                w = stack.pop()
                on_stack.discard(w)
                component.append(w)
                if w == node:
                    break
            if len(component) > 1 or node in graph.get(node, set()):
                result.append(sorted(component))

    import sys

    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, len(graph) * 4 + 100))
    try:
        for node in sorted(graph):
            if node not in indices:
                strongconnect(node)
    finally:
        sys.setrecursionlimit(old_limit)
    return result


def orphans(spec: Spec) -> list[str]:
    """Components with no dependency edges in or out (isolated nodes)."""
    referenced: set[str] = set()
    for name, comp in spec.components.items():
        for upstream in comp.depends_on:
            if upstream in spec.components:
                referenced.add(upstream)
                referenced.add(name)
    return sorted(n for n in spec.components if n not in referenced)


def undefined_references(spec: Spec) -> dict[str, list[str]]:
    """Map each component to the names it depends on that are not defined.

    Flow stages may legitimately reference conceptual labels that were never
    declared as components; surfacing them helps tighten a spec.
    """
    missing: dict[str, list[str]] = {}
    for name, comp in spec.components.items():
        gaps = [u for u in comp.depends_on if u not in spec.components]
        if gaps:
            missing[name] = sorted(set(gaps))
    return missing


def undefined_flow_stages(spec: Spec) -> list[str]:
    """Flow stage labels that are not registered as components."""
    undefined: set[str] = set()
    for flow in spec.flows:
        for stage in flow.stages:
            if stage not in spec.components:
                undefined.add(stage)
    return sorted(undefined)


def flow_dep_order_issues(spec: Spec) -> list[str]:
    """Stages that run before a declared ``depends_on`` upstream."""
    issues: list[str] = []
    for flow in spec.flows:
        seen: set[str] = set()
        for stage in flow.stages:
            comp = spec.components.get(stage)
            if comp:
                for dep in comp.depends_on:
                    if dep not in seen:
                        issues.append(
                            f"flow {flow.name!r}: stage {stage!r} runs before dependency {dep!r}"
                        )
            seen.add(stage)
    return issues


@dataclass
class LintReport:
    component_count: int
    flow_count: int
    cycles: list[list[str]] = field(default_factory=list)
    orphans: list[str] = field(default_factory=list)
    undefined_references: dict[str, list[str]] = field(default_factory=dict)
    undefined_flow_stages: list[str] = field(default_factory=list)
    flow_dep_order_issues: list[str] = field(default_factory=list)
    kinds: dict[str, int] = field(default_factory=dict)

    @property
    def has_blocking_issues(self) -> bool:
        # Cycles break build ordering; treat them as blocking. Orphans and
        # undefined references are warnings, not errors.
        return bool(self.cycles)

    def to_dict(self) -> dict:
        return {
            "component_count": self.component_count,
            "flow_count": self.flow_count,
            "cycles": self.cycles,
            "orphans": self.orphans,
            "undefined_references": self.undefined_references,
            "undefined_flow_stages": self.undefined_flow_stages,
            "flow_dep_order_issues": self.flow_dep_order_issues,
            "kinds": self.kinds,
        }


def lint(spec: Spec) -> LintReport:
    kinds: dict[str, int] = {}
    for comp in spec.components.values():
        kinds[comp.kind] = kinds.get(comp.kind, 0) + 1
    return LintReport(
        component_count=len(spec.components),
        flow_count=len(spec.flows),
        cycles=find_cycles(spec),
        orphans=orphans(spec),
        undefined_references=undefined_references(spec),
        undefined_flow_stages=undefined_flow_stages(spec),
        flow_dep_order_issues=flow_dep_order_issues(spec),
        kinds=dict(sorted(kinds.items())),
    )
