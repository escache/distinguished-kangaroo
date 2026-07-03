"""Parse executable graph specifications from JSON, TOML, or YAML."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .graph_schema import (
    ExecutionGraph,
    ExecutionNode,
    Policy,
    TypedEdge,
    VerificationRelaySpec,
)


def _load_raw(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
    elif suffix == ".toml":
        import tomllib

        data = tomllib.loads(text)
    elif suffix in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ImportError(
                "YAML graph specs require PyYAML: pip install pyyaml"
            ) from exc
        data = yaml.safe_load(text)
    else:
        raise ValueError(f"unsupported graph spec format: {suffix}")
    if not isinstance(data, dict):
        raise ValueError("graph spec root must be a mapping")
    return data


def parse_graph(data: dict[str, Any]) -> ExecutionGraph:
    """Parse a graph specification dict into an :class:`ExecutionGraph`."""
    graph = ExecutionGraph(title=str(data.get("title", data.get("name", ""))))

    relay_raw = data.get("verification_relay") or data.get("relay")
    graph.verification_relay = VerificationRelaySpec.from_dict(relay_raw)

    policies = data.get("policies") or {}
    if isinstance(policies, dict):
        for name, body in policies.items():
            graph.policies[str(name)] = Policy.from_dict(str(name), body)

    modules = data.get("modules") or data.get("categories") or {}
    if isinstance(modules, dict):
        for mod, node_ids in modules.items():
            if isinstance(node_ids, list):
                graph.modules[str(mod)] = [str(n) for n in node_ids]

    nodes_raw = data.get("nodes") or data.get("processes") or []
    if isinstance(nodes_raw, dict):
        for node_id, body in nodes_raw.items():
            if isinstance(body, dict):
                body = {**body, "id": body.get("id", node_id)}
            graph.add_node(ExecutionNode.from_dict(body))
    elif isinstance(nodes_raw, list):
        for item in nodes_raw:
            graph.add_node(ExecutionNode.from_dict(item))

    single = data.get("process") or data.get("node")
    if single:
        graph.add_node(ExecutionNode.from_dict(single))

    edges_raw = data.get("edges") or data.get("typed_edges") or []
    if isinstance(edges_raw, list):
        for item in edges_raw:
            graph.add_edge(TypedEdge.from_dict(item))

    flow = data.get("execution_flow") or data.get("execution_graph") or data.get("flow")
    if isinstance(flow, list):
        graph.execution_flow = [str(n) for n in flow]
    elif isinstance(flow, dict):
        stages = flow.get("stages") or flow.get("phases") or []
        graph.execution_flow = [str(s) for s in stages]

    return graph


def parse_graph_file(path: str | Path) -> ExecutionGraph:
    return parse_graph(_load_raw(path))
