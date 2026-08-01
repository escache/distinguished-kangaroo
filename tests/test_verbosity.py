from agentflow.context import RunContext
from agentflow.harness import ActionOutcome
from agentflow.runbook import Step
from agentflow.steptypes import build_http
from agentflow.verbosity import (
    effective_verbosity,
    format_action_outcome,
    output_hint,
    print_action_outcomes,
)


def test_output_hint_summarizes_structured_output():
    assert "exit=0" in output_hint({"exit": 0, "stdout": "ok"})
    assert "dry-run" in output_hint({"dry_run": True, "status": 200})
    assert "status=503" in output_hint({"status": 503, "body": "down"})
    assert "severity=SEV1" in output_hint({"severity": "SEV1", "service": "payment-api"})


def test_format_action_outcome_default_is_verbose():
    outcome = ActionOutcome(
        "health",
        "passed",
        1,
        result=type("R", (), {"output": {"status": 200, "duration_s": 0.04}, "error": None, "logs": []})(),
    )
    lines = format_action_outcome(
        outcome,
        seq=6,
        total=8,
        step_type="http",
        step_name="Post-rollback health probe",
        verbosity=1,
    )
    assert any("6/8 health (http)" in line for line in lines)
    assert any("status=200" in line for line in lines)
    assert any("Post-rollback" in line for line in lines)


def test_format_action_outcome_quiet():
    outcome = ActionOutcome("rollback", "passed", 1)
    lines = format_action_outcome(outcome, verbosity=0)
    assert lines == ["  [ok] rollback x1"]


def test_format_action_outcome_full_output_at_high_verbosity():
    outcome = ActionOutcome(
        "notify",
        "passed",
        1,
        result=type(
            "R",
            (),
            {"output": {"dry_run": True, "payload": {"text": "hello"}}, "error": None, "logs": ["webhook dry-run"]},
        )(),
    )
    lines = format_action_outcome(outcome, verbosity=3)
    assert any("log: webhook dry-run" in line for line in lines)
    assert any('"dry_run": true' in line for line in lines)


def test_print_action_outcomes_with_stored_steps(capsys):
    ctx = RunContext()
    step = Step(id="health", type="http", name="Health probe", params={"url": "http://x"})
    outcome = build_http(step)(ctx)
    outcomes = [ActionOutcome("health", "passed" if outcome.ok else "failed", 1, result=outcome)]
    stored_steps = [
        {
            "action": "health",
            "type": "http",
            "started_at": 1.0,
            "finished_at": 1.05,
            "output": outcome.output,
        }
    ]
    print_action_outcomes(
        outcomes,
        steps_by_id={"health": step},
        stored_steps=stored_steps,
        verbosity=1,
    )
    captured = capsys.readouterr().out
    assert "1/1 health (http)" in captured
    assert "Health probe" in captured


def test_effective_verbosity_flags():
    from argparse import Namespace

    assert effective_verbosity(Namespace(quiet=False, verbose=0), base=1) == 1
    assert effective_verbosity(Namespace(quiet=True, verbose=2), base=1) == 0
    assert effective_verbosity(Namespace(quiet=False, verbose=2), base=1) == 3
