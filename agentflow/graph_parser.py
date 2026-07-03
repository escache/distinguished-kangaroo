"""Parse executable graph and system execution specifications."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .graph_architecture import (
    BalanceObject,
    CheckObject,
    GovernanceLayer,
    GraphEdge,
    NodeSpec,
    PolicySpec,
    SystemExecutionSpec,
)
from .graph_schema import ExecutionGraph, ExecutionNode, Policy, TypedEdge, VerificationRelaySpec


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


def parse_system(data: dict[str, Any]) -> SystemExecutionSpec:
    """Parse a complete execution architecture specification."""
    system = SystemExecutionSpec(title=str(data.get("title", data.get("name", ""))))

    gov = data.get("governance") or data.get("system", {}).get("governance")
    if gov:
        system.governance = GovernanceLayer.from_dict(gov)

    pipeline = data.get("verification_pipeline") or data.get("verification_relay")
    if isinstance(pipeline, dict):
        pipeline = pipeline.get("stages") or pipeline.get("pipeline")
    if isinstance(pipeline, list):
        system.verification_pipeline = [str(s) for s in pipeline]

    policies = data.get("policies") or {}
    if isinstance(policies, dict):
        for name, body in policies.items():
            system.policies[str(name)] = PolicySpec.from_dict(str(name), body)

    checks = data.get("checks") or {}
    if isinstance(checks, dict):
        for cid, body in checks.items():
            system.checks[str(cid)] = CheckObject.from_dict(str(cid), body)

    balances = data.get("balances") or data.get("consensus") or {}
    if isinstance(balances, dict):
        for bid, body in balances.items():
            system.balances[str(bid)] = BalanceObject.from_dict(str(bid), body)

    nodes_raw = data.get("nodes") or data.get("processes") or []
    if isinstance(nodes_raw, dict):
        for node_id, body in nodes_raw.items():
            if isinstance(body, dict):
                body = {**body, "id": body.get("id", node_id)}
            node = NodeSpec.from_dict(body)
            system.nodes[node.id] = node
    elif isinstance(nodes_raw, list):
        for item in nodes_raw:
            node = NodeSpec.from_dict(item)
            system.nodes[node.id] = node

    single = data.get("process") or data.get("node")
    if single:
        node = NodeSpec.from_dict(single)
        system.nodes[node.id] = node

    edges_raw = data.get("edges") or data.get("typed_edges") or []
    if isinstance(edges_raw, list):
        for item in edges_raw:
            system.edges.append(GraphEdge.from_dict(item))

    flow = data.get("execution_flow") or data.get("execution_graph")
    if isinstance(flow, list):
        system.execution_flow = [str(n) for n in flow]
    elif isinstance(flow, dict):
        system.execution_flow = [str(s) for s in (flow.get("stages") or flow.get("phases") or [])]

    modules = data.get("modules") or data.get("categories") or {}
    if isinstance(modules, dict):
        for mod, ids in modules.items():
            if isinstance(ids, list):
                system.modules[str(mod)] = [str(n) for n in ids]

    return system


def parse_system_file(path: str | Path) -> SystemExecutionSpec:
    return parse_system(_load_raw(path))


def parse_graph(data: dict[str, Any]) -> ExecutionGraph:
    """Parse v1 graph spec (backward compatible)."""
    if data.get("governance") or data.get("checks") or _has_rich_nodes(data):
        return parse_system(data).to_legacy_graph()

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
        graph.execution_flow = [str(s) for s in (flow.get("stages") or flow.get("phases") or [])]

    return graph


def _has_rich_nodes(data: dict[str, Any]) -> bool:
    nodes = data.get("nodes")
    if not isinstance(nodes, dict):
        return False
    for body in nodes.values():
        if isinstance(body, dict) and (
            "recovery" in body or "required_state" in body or "security_policies" in body
        ):
            return True
    return False


def parse_graph_file(path: str | Path) -> ExecutionGraph:
    return parse_graph(_load_raw(path))
