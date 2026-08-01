from agentflow.parser import parse_text
from agentflow.schema import Spec

TREE_SAMPLE = """
1. INITIALIZATION FRAMEWORK
\u251c\u2500\u2500 Bootstrap Protocol
\u2502   \u251c\u2500\u2500 BEGIN_GATEWAY_ZERO_TRANSFER (Line 1)
\u2502   \u2514\u2500\u2500 INIT_87_SECURE_FORWARD (Line 33)
"""

FLOW_SAMPLE = """
1. INITIALIZATION \u2192 MEMORY FLOW
\u251c\u2500\u2500 Primary Data Path
\u2502   \u251c\u2500\u2500 BEGIN_GATEWAY_ZERO_TRANSFER
\u2502   \u2502   \u2514\u2500\u2500> BUFFER_VERIFY_SEQUENCE
\u2502   \u2514\u2500\u2500 CRYPTO_UNIFORM_NET_ENABLE
\u2502       \u2514\u2500\u2500> BUFFER_ZONE_PROTOCOL
"""

CHAIN_SAMPLE = """
\u2502   \u251c\u2500\u2500 INIT_87_SECURE_FORWARD
\u2502   \u2502   \u2514\u2500\u2500> PROCESS_WAIT_BUFFER_ECHO
\u2502   \u2502       \u2514\u2500\u2500> TRANSFER_NET_VERIFY_MEMORY
"""

CONCEPTUAL = "\u2502   \u2514\u2500\u2500> INIT \u2192 SECURITY \u2192 MEMORY \u2192 PROCESS\n"


def test_components_are_extracted_with_kind_and_verify():
    spec = parse_text(TREE_SAMPLE)
    assert "BEGIN_GATEWAY_ZERO_TRANSFER" in spec.components
    comp = spec.components["BEGIN_GATEWAY_ZERO_TRANSFER"]
    assert comp.kind == "begin"
    assert comp.verify, "every component should get default verify checks"
    assert comp.source_lines == [1]  # picked up from the (Line 1) annotation


def test_continuation_arrow_builds_edge_to_correct_source():
    spec = parse_text(FLOW_SAMPLE)
    edges = {tuple(f.stages) for f in spec.flows}
    assert ("BEGIN_GATEWAY_ZERO_TRANSFER", "BUFFER_VERIFY_SEQUENCE") in edges
    assert ("CRYPTO_UNIFORM_NET_ENABLE", "BUFFER_ZONE_PROTOCOL") in edges
    # The source component should record the dependency wiring.
    assert "BEGIN_GATEWAY_ZERO_TRANSFER" in spec.components["BUFFER_VERIFY_SEQUENCE"].depends_on


def test_header_chain_is_not_polluted_by_previous_component():
    # "INITIALIZATION -> MEMORY" is a native chain; it must NOT absorb a stray
    # component from a preceding tree line.
    spec = parse_text("FOO_BAR_BAZ (Line 5)\n1. INITIALIZATION \u2192 MEMORY FLOW\n")
    init_flows = [f for f in spec.flows if f.stages[0] == "INITIALIZATION"]
    assert init_flows
    assert init_flows[0].stages == ["INITIALIZATION", "MEMORY"]


def test_multiline_chain_links_sequentially():
    spec = parse_text(CHAIN_SAMPLE)
    edges = {tuple(f.stages) for f in spec.flows}
    assert ("INIT_87_SECURE_FORWARD", "PROCESS_WAIT_BUFFER_ECHO") in edges
    assert ("PROCESS_WAIT_BUFFER_ECHO", "TRANSFER_NET_VERIFY_MEMORY") in edges


def test_conceptual_word_chain_parsed():
    spec = parse_text(CONCEPTUAL)
    chains = [f.stages for f in spec.flows if f.stages[0] == "INIT"]
    assert ["INIT", "SECURITY", "MEMORY", "PROCESS"] in chains


def test_no_duplicate_flows():
    spec = parse_text(FLOW_SAMPLE + FLOW_SAMPLE)
    signatures = [tuple(f.stages) for f in spec.flows]
    assert len(signatures) == len(set(signatures))


def test_spec_roundtrips_through_json():
    spec = parse_text(FLOW_SAMPLE)
    restored = Spec.from_json(spec.to_json())
    assert set(restored.components) == set(spec.components)
    assert [f.stages for f in restored.flows] == [f.stages for f in spec.flows]


def test_spec_roundtrips_through_toml():
    spec = parse_text(FLOW_SAMPLE)
    restored = Spec.from_toml(spec.to_toml())
    assert set(restored.components) == set(spec.components)
    assert [f.stages for f in restored.flows] == [f.stages for f in spec.flows]
