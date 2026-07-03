"""Tests for executable graph specifications."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentflow.graph_compile import GraphExecutor, compile_graph
from agentflow.graph_parser import parse_graph, parse_graph_file
from agentflow.graph_schema import ExecutionGraph, ExecutionNode, Policy, TypedEdge


SPEC_DIR = Path(__file__).parent.parent / "life" / "spec"


def test_parse_minimal_json():
    graph = parse_graph_file(SPEC_DIR / "minimal.graph.json")
    assert graph.title == "Minimal graph test"
    assert set(graph.nodes) == {"upstream", "downstream"}
    assert graph.policies["ReadyPolicy"].conditions == ["exists upstream.state"]


def test_ordered_nodes_from_execution_flow():
    graph = parse_graph_file(SPEC_DIR / "minimal.graph.json")
    assert graph.ordered_nodes() == ["upstream", "downstream"]


def test_compile_expands_relay_pipeline():
    graph = parse_graph_file(SPEC_DIR / "minimal.graph.json")
    bundle = compile_graph(graph)
    flow = bundle.spec.flows[0]
    assert "upstream__execute" in flow.stages
    assert "downstream__relay_structural" in flow.stages
    assert flow.stages.index("upstream__execute") < flow.stages.index("downstream__execute")


def test_graph_executor_runs_minimal_chain():
    graph = parse_graph_file(SPEC_DIR / "minimal.graph.json")
    bundle = compile_graph(graph)
    result = GraphExecutor(bundle).run()
    assert result["passed"] is True
    assert "upstream" in result["nodes"]
    kinds = {e["kind"] for e in result["events"]}
    assert "relay_stage" in kinds
    assert "node_completed" in kinds


def test_process_node_from_dict():
    node = ExecutionNode.from_dict(
        {
            "process": {
                "id": "PROCESS_WAIT_BUFFER_ECHO",
                "phase": "Process",
                "requires": ["A", "B"],
                "executes": ["wait", "echo"],
                "verifies": ["checksum"],
                "outputs": ["PROCESS_READY"],
                "on_failure": {"retry": 3, "rollback": "A"},
                "audit": {"hash": True},
            }
        }
    )
    assert node.id == "PROCESS_WAIT_BUFFER_ECHO"
    assert node.requires == ["A", "B"]
    assert node.on_failure.retry == 3


def test_typed_edge_relation():
    edge = TypedEdge.from_dict(
        {"from": "KEY_UNIFORM_VERIFY_642", "to": "BUFFER_VERIFY_SEQUENCE", "relation": "provides_key"}
    )
    assert edge.relation == "provides_key"


@pytest.mark.skipif(
    not (SPEC_DIR / "process_wait_buffer_echo.graph.yaml").exists(),
    reason="yaml spec present",
)
def test_parse_yaml_process_spec():
    try:
        import yaml  # noqa: F401
    except ImportError:
        pytest.skip("pyyaml not installed")
    graph = parse_graph_file(SPEC_DIR / "process_wait_buffer_echo.graph.yaml")
    node = graph.nodes["PROCESS_WAIT_BUFFER_ECHO"]
    assert node.phase == "Process"
    assert "BUFFER_VERIFY_SEQUENCE" in node.requires
    assert node.requires_policies == ["GatewayIntegrity", "BufferIntegrity", "KeyUniformity"]
    assert node.executes == ["wait", "echo"]


def test_topological_from_edges():
    graph = ExecutionGraph()
    graph.add_node(ExecutionNode(id="a"))
    graph.add_node(ExecutionNode(id="b", requires=["a"]))
    graph.add_edge(TypedEdge("a", "b", "provides"))
    assert graph.ordered_nodes() == ["a", "b"]
