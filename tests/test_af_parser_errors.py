"""Parser error cases for the AgentFlow language."""

from __future__ import annotations

import pytest

from agentflow.af_compile import compile_text
from agentflow.af_parser import parse_text


def test_duplicate_component_rejected():
    with pytest.raises(ValueError, match="duplicate component"):
        parse_text(
            """
            component a {
              responsibility: "first"
              do: noop()
            }
            component a {
              responsibility: "second"
              do: noop()
            }
            component b {
              responsibility: "other"
            }
            flow f {
              a -> b
            }
            """,
            source="dup.af",
        )


def test_missing_responsibility_rejected():
    with pytest.raises(ValueError, match="responsibility is required"):
        compile_text(
            """
            component a {
              do: noop()
            }
            component b {
              responsibility: "y"
            }
            flow f {
              a -> b
            }
            """,
            source="bad.af",
        )


def test_nested_block_rejected():
    with pytest.raises(ValueError, match="nested block"):
        parse_text(
            """
            component outer {
              responsibility: "x"
              component inner {
                responsibility: "y"
              }
            }
            component b {
              responsibility: "y"
            }
            flow f {
              outer -> b
            }
            """,
            source="nested.af",
        )


def test_unclosed_block_rejected():
    with pytest.raises(ValueError, match="unclosed"):
        parse_text(
            """
            component a {
              responsibility: "x"
            """,
            source="open.af",
        )


def test_flow_needs_two_stages():
    with pytest.raises(ValueError, match="flow body must be|at least two stages"):
        parse_text(
            """
            component a {
              responsibility: "x"
            }
            flow f {
              a
            }
            """,
            source="flow.af",
        )


def test_unknown_component_field():
    with pytest.raises(ValueError, match="unknown component field"):
        parse_text(
            """
            component a {
              responsibility: "x"
              mystery: value
            }
            component b {
              responsibility: "y"
            }
            flow f {
              a -> b
            }
            """,
            source="field.af",
        )


def test_invalid_gate_expression_at_runtime():
    from agentflow.af_gates import evaluate_gate
    from agentflow.context import ProcessResult, RunContext

    ok, msg = evaluate_gate("not a valid gate", "x", ProcessResult("x", ok=True), RunContext())
    assert not ok
    assert "invalid gate" in msg
