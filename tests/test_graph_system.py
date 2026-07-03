"""Tests for complete system execution architecture specs."""

from __future__ import annotations

from pathlib import Path

import pytest

SPEC_DIR = Path(__file__).parent.parent / "life" / "spec"


def test_parse_system_spec():
    path = SPEC_DIR / "init_process_system.graph.yaml"
    try:
        import yaml  # noqa: F401
    except ImportError:
        pytest.skip("pyyaml not installed")
    from agentflow.graph_parser import parse_system_file

    system = parse_system_file(path)
    assert system.governance.mission.objectives
    assert "PROCESS_WAIT_BUFFER_ECHO" in system.nodes
    node = system.nodes["PROCESS_WAIT_BUFFER_ECHO"]
    assert node.balance_ref == "ProcessConsensus"
    assert node.recovery.retry.max_attempts == 3
    assert "execute" in system.verification_pipeline


def test_compile_system_pipeline():
    try:
        import yaml  # noqa: F401
    except ImportError:
        pytest.skip("pyyaml not installed")
    from agentflow.graph_compile import compile_system
    from agentflow.graph_parser import parse_system_file

    system = parse_system_file(SPEC_DIR / "init_process_system.graph.yaml")
    bundle = compile_system(system)
    flow = bundle.spec.flows[0]
    assert "PROCESS_WAIT_BUFFER_ECHO__execute" in flow.stages
    assert any("__relay_semantic" in s for s in flow.stages)


def test_system_executor_lifecycle():
    try:
        import yaml  # noqa: F401
    except ImportError:
        pytest.skip("pyyaml not installed")
    from agentflow.graph_compile import GraphExecutor, compile_system
    from agentflow.graph_parser import parse_system_file

    system = parse_system_file(SPEC_DIR / "init_process_system.graph.yaml")
    bundle = compile_system(system)
    result = GraphExecutor(bundle).run()
    assert "lifecycle" in result
    assert result["governance"]
    kinds = {e["kind"] for e in result["events"]}
    assert "governance_applied" in kinds
