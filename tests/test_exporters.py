from agentflow.exporters import to_agents_md, to_markdown, to_mermaid
from agentflow.schema import Component, Flow, Spec


def _spec():
    spec = Spec()
    spec.add_component(
        Component(
            name="ALPHA_ONE",
            kind="alpha",
            responsibility="Does alpha things",
            verify=["`ALPHA_ONE` exists.", "Has a test."],
        )
    )
    spec.add_component(
        Component(
            name="BETA_TWO",
            kind="beta",
            responsibility="Does beta things",
            depends_on=["ALPHA_ONE"],
            verify=["`BETA_TWO` exists."],
        )
    )
    spec.add_flow(Flow(name="flow_001", stages=["ALPHA_ONE", "BETA_TWO"]))
    return spec


def test_agents_md_contains_contracts_and_flows():
    text = to_agents_md(_spec(), title="Demo")
    assert "# Demo — agent context" in text
    assert "`ALPHA_ONE`" in text
    assert "Verification:" in text
    assert "Depends on: `ALPHA_ONE`" in text
    assert "flow_001" in text


def test_markdown_table_lists_components():
    text = to_markdown(_spec())
    assert "| Component | Kind | Depends on | Verify checks |" in text
    assert "`ALPHA_ONE`" in text
    assert "`BETA_TWO`" in text


def test_mermaid_flows_render_edges():
    text = to_mermaid(_spec(), source="flows")
    assert text.startswith("```mermaid")
    assert "flowchart LR" in text
    assert "ALPHA_ONE --> BETA_TWO" in text


def test_mermaid_deps_render_dependency_edges():
    text = to_mermaid(_spec(), source="deps")
    assert "ALPHA_ONE --> BETA_TWO" in text


def test_mermaid_sanitizes_node_ids():
    spec = Spec()
    spec.add_component(Component(name="WEIRD-NAME.1"))
    spec.add_component(Component(name="OK_TWO"))
    spec.add_flow(Flow(name="f", stages=["WEIRD-NAME.1", "OK_TWO"]))
    text = to_mermaid(spec)
    assert "WEIRD_NAME_1" in text  # id sanitized
    assert '"WEIRD-NAME.1"' in text  # label preserved


def test_mermaid_truncates_to_max_edges():
    spec = Spec()
    stages = [f"N_{i:02d}" for i in range(10)]
    for name in stages:
        spec.add_component(Component(name=name))
    spec.add_flow(Flow(name="f", stages=stages))
    text = to_mermaid(spec, max_edges=3)
    assert "truncated to 3 edges" in text
