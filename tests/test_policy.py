"""Tests for the policy engine."""

from __future__ import annotations

import pytest

from agentflow.harness import Harness
from agentflow.context import RunContext
from agentflow.policy import (
    PolicyDocument,
    evaluate_pre_action,
    extract_shell_cmd,
    load_policy,
)
from agentflow.schema import Component, Flow, Spec


def test_extract_shell_cmd():
    assert extract_shell_cmd('shell("echo hi")') == "echo hi"


def test_deny_shell_pattern():
    policy = PolicyDocument(deny_shell=["rm -rf *"])
    spec = Spec()
    spec.add_component(
        Component(
            name="nuke",
            kind="shell",
            impl='shell("rm -rf /")',
            gates=["exit == 0"],
        )
    )
    decision = evaluate_pre_action("nuke", spec, policy)
    assert not decision.allowed
    assert decision.rule_id == "deny_shell"


def test_allow_shell_enforced():
    policy = PolicyDocument(allow_shell=["echo *"])
    spec = Spec()
    spec.add_component(
        Component(name="ok", kind="shell", impl='shell("echo hi")', gates=["exit == 0"])
    )
    spec.add_component(
        Component(name="bad", kind="shell", impl='shell("curl evil")', gates=["exit == 0"])
    )
    assert evaluate_pre_action("ok", spec, policy).allowed
    assert not evaluate_pre_action("bad", spec, policy).allowed


def test_require_gates():
    policy = PolicyDocument(require_gates=True)
    spec = Spec()
    spec.add_component(Component(name="bare", kind="noop", impl="noop()"))
    assert not evaluate_pre_action("bare", spec, policy).allowed


def test_harness_blocks_policy_violation():
    spec = Spec()
    spec.add_component(
        Component(
            name="nuke",
            kind="shell",
            impl='shell("rm -rf /tmp/test")',
            gates=["exit == 0"],
        )
    )
    spec.add_component(Component(name="done", kind="noop", impl="noop()"))
    spec.add_flow(Flow(name="f", stages=["nuke", "done"]))
    from agentflow.af_compile import registry_from_spec

    policy = PolicyDocument(deny_shell=["rm -rf *"])
    harness = Harness(
        spec,
        registry=registry_from_spec(spec),
        policy=policy,
        stop_on_failure=True,
    )
    report = harness.run_flow("f", RunContext())
    assert not report.passed
    assert "policy denied" in (report.outcomes[0].reason or "")


def test_load_policy_from_toml(tmp_path):
    path = tmp_path / "p.toml"
    path.write_text(
        """
[policy]
require_gates = true

[policy.shell]
deny = ["bad *"]
""",
        encoding="utf-8",
    )
    doc = load_policy(path)
    assert doc.require_gates
    assert doc.deny_shell == ["bad *"]
