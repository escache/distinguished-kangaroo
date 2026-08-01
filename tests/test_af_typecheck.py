"""Compile-time type checking for the AgentFlow language."""

from __future__ import annotations

import pytest

from agentflow.af_parser import parse_text
from agentflow.af_typecheck import assert_typecheck, typecheck_program


def test_typecheck_accepts_valid_deploy():
    src = """
flow deploy(version: string) {
  set_version -> finish
}

component set_version {
  responsibility: "pin"
  do: set(version = $version)
  produces: version
  gate: exists version
}

component finish {
  responsibility: "done"
  depends_on: set_version
  gate: exists version
}
"""
    program = parse_text(src, source="ok.af")
    assert not typecheck_program(program)


def test_typecheck_rejects_unknown_field():
    src = """
flow f {
  build -> check
}

component build {
  responsibility: "b"
  do: shell("true")
  gate: build.exit == 0
}

component check {
  responsibility: "c"
  depends_on: build
  gate: build.stderr contains "nope"
}
"""
    program = parse_text(src, source="bad.af")
    errors = typecheck_program(program)
    assert errors
    assert "stderr" in str(errors[0])


def test_typecheck_rejects_unknown_ref():
    src = """
flow f {
  a -> b
}

component a {
  responsibility: "a"
  do: noop()
}

component b {
  responsibility: "b"
  depends_on: a
  gate: exists missing_key
}
"""
    program = parse_text(src, source="bad.af")
    errors = typecheck_program(program)
    assert any("missing_key" in str(e) for e in errors)


def test_typecheck_reports_gate_line():
    src = """
flow f {
  a -> b
}

component a {
  responsibility: "a"
  do: noop()
}

component b {
  responsibility: "b"
  depends_on: a
  gate: exists not_there
}
"""
    program = parse_text(src, source="prog.af")
    errors = typecheck_program(program)
    assert any("prog.af:" in str(e) for e in errors)


def test_compile_fails_on_type_error():
    from agentflow.af_compile import compile_text

    with pytest.raises(ValueError, match="typecheck failed"):
        compile_text(
            """
            flow f { a -> b }
            component a { responsibility: "a" do: noop() }
            component b {
              responsibility: "b"
              depends_on: a
              gate: exists ghost
            }
            """,
            source="x.af",
        )


def test_gate_failure_cites_af_line():
    from agentflow.af_compile import compile_text
    from agentflow.harness import Harness
    from agentflow.context import RunContext

    bundle = compile_text(
        """
        flow f { a -> b }
        component a {
          responsibility: "a"
          do: set(x = "1")
          produces: x
        }
        component b {
          responsibility: "b"
          depends_on: a
          gate: x == "wrong"
        }
        """,
        source="lines.af",
    )
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    outcome = harness.run_action("b", RunContext())
    assert outcome.status == "failed"
    assert ".af:" in (outcome.reason or "")


def test_approve_blocks_without_env():
    from agentflow.af_compile import compile_text
    from agentflow.harness import Harness
    from agentflow.context import RunContext

    bundle = compile_text(
        """
        flow f { a -> b }
        component a { responsibility: "a" do: noop() }
        component b {
          responsibility: "b"
          depends_on: a
          approve: oncall
          do: noop()
        }
        """,
        source="approve.af",
    )
    harness = Harness(bundle.spec, registry=bundle.registry)
    ctx = RunContext()
    ctx.set("x", "1")  # satisfy any deps
    report = harness.run_flow("f", ctx)
    assert not report.passed
    assert report.pending
    assert "approval required" in (report.outcomes[-1].reason or "")
