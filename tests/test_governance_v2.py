"""Tests for language v2 utilities, HITL resume, emit, anchor, and tools."""

from __future__ import annotations

import json
from pathlib import Path

from agentflow.af_emit import EmitRequest, emit_with_repair
from agentflow.af_parser import parse_file, parse_text
from agentflow.af_typecheck import typecheck_program
from agentflow.anchor import anchor_run_chain
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.runner import HarnessRunner
from agentflow.runstore import RunStore
from agentflow.tools import PolicyWrappedTool

ROOT = Path(__file__).resolve().parents[1]


def test_flow_param_defaults_applied():
    src = """
flow f(version: string = "9.9.9") {
  a -> b
}
component a {
  responsibility: "set"
  do: set(version = $version)
  produces: version
}
component b {
  responsibility: "check"
  depends_on: a
  gate: version == "9.9.9"
}
"""
    from agentflow.af_compile import compile_text

    bundle = compile_text(src)
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    report = harness.run_flow("f", RunContext())
    assert report.passed


def test_import_merges_common_module():
    program = parse_file(str(ROOT / "examples" / "import_demo.af"))
    assert "health_check" in program.components
    assert not typecheck_program(program)


def test_hitl_pause_and_resume(tmp_path):
    from agentflow.af_compile import compile_text

    src = """
flow f { a -> b }
component a {
  responsibility: "prep"
  do: set(x = "1")
  produces: x
}
component b {
  responsibility: "needs approval"
  depends_on: a
  approve: oncall
  do: noop()
}
"""
    af_path = tmp_path / "demo.af"
    af_path.write_text(src, encoding="utf-8")
    bundle = compile_text(src)
    store = RunStore(str(tmp_path / "runs.db"))
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    runner = HarnessRunner(store=store)
    record = runner.run_flow(
        harness,
        "f",
        source=str(af_path),
        ctx=RunContext(),
    )
    assert record.status == "pending_approval"
    resumed = runner.resume_flow(harness, record.run_id, approved_by="alice")
    assert resumed.status == "passed"


def test_emit_with_repair_typechecks():
    req = EmitRequest(goal="deploy smoke", stages=["prepare", "verify"])
    src, notes = emit_with_repair(req)
    program = parse_text(src, source="emitted.af")
    assert not typecheck_program(program)
    assert any("ok" in n for n in notes)


def test_anchor_writes_file(tmp_path):
    from agentflow.af_compile import compile_file

    store = RunStore(str(tmp_path / "runs.db"))
    bundle = compile_file(str(ROOT / "examples" / "deploy.af"))
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    record = HarnessRunner(store=store).run_flow(
        harness,
        "deploy",
        source=str(ROOT / "examples" / "deploy.af"),
    )
    anchor_path = tmp_path / "anchor.json"
    result = anchor_run_chain(store, record.run_id, anchor_path)
    assert result["ok"]
    payload = json.loads(anchor_path.read_text(encoding="utf-8"))
    assert payload["run_id"] == record.run_id


def test_policy_wrapped_tool_invokes():
    calls: list[str] = []

    def echo(_ctx, params):
        calls.append(params.get("msg", ""))
        return params.get("msg")

    tool = PolicyWrappedTool("echo", echo)
    result = tool.invoke(RunContext(), {"msg": "hi"})
    assert result.ok
    assert calls == ["hi"]
