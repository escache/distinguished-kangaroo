import pytest

from agentflow.analysis import (
    CycleError,
    dependency_graph,
    find_cycles,
    lint,
    orphans,
    topological_order,
    undefined_references,
)
from agentflow.schema import Component, Spec


def _spec(edges):
    """Build a spec where ``edges`` is a list of (upstream, downstream)."""
    spec = Spec()
    names = {n for pair in edges for n in pair}
    for name in names:
        spec.add_component(Component(name=name))
    for upstream, downstream in edges:
        spec.components[downstream].depends_on.append(upstream)
    return spec


def test_dependency_graph_direction():
    spec = _spec([("A_ONE", "B_TWO")])
    graph = dependency_graph(spec)
    assert "B_TWO" in graph["A_ONE"]
    assert graph["B_TWO"] == set()


def test_topological_order_respects_dependencies():
    spec = _spec([("A_ONE", "B_TWO"), ("B_TWO", "C_THREE")])
    order = topological_order(spec)
    assert order.index("A_ONE") < order.index("B_TWO") < order.index("C_THREE")


def test_topological_order_is_deterministic():
    spec = _spec([("A_ONE", "C_THREE"), ("B_TWO", "C_THREE")])
    assert topological_order(spec) == topological_order(spec)


def test_cycle_detection_and_error():
    spec = _spec([("A_ONE", "B_TWO"), ("B_TWO", "A_ONE")])
    cycles = find_cycles(spec)
    assert cycles == [["A_ONE", "B_TWO"]]
    with pytest.raises(CycleError):
        topological_order(spec)


def test_self_loop_is_a_cycle():
    spec = Spec()
    spec.add_component(Component(name="SELF_LOOP", depends_on=["SELF_LOOP"]))
    assert find_cycles(spec) == [["SELF_LOOP"]]


def test_orphans_and_undefined_references():
    spec = _spec([("A_ONE", "B_TWO")])
    spec.add_component(Component(name="LONE_NODE"))
    spec.components["B_TWO"].depends_on.append("GHOST_REF")
    assert "LONE_NODE" in orphans(spec)
    assert undefined_references(spec)["B_TWO"] == ["GHOST_REF"]


def test_lint_report_shape():
    spec = _spec([("A_ONE", "B_TWO"), ("B_TWO", "A_ONE")])
    report = lint(spec)
    assert report.component_count == 2
    assert report.has_blocking_issues  # cycle present
    assert report.to_dict()["cycles"]
