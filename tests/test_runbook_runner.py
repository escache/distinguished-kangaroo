from agentflow.runbook import Runbook, Step, from_dict
from agentflow.runner import RunbookRunner
from agentflow.runstore import RunStore


def _deploy_runbook():
    return from_dict(
        {
            "name": "deploy",
            "steps": [
                {"id": "set_v", "type": "set", "params": {"values": {"version": "9.9"}}},
                {"id": "tests", "type": "shell", "params": {"cmd": "true"}},
                {"id": "gate", "type": "check", "params": {"ref": "tests.exit", "op": "equals", "value": 0}},
            ],
        }
    )


def test_runbook_validate_catches_problems():
    rb = Runbook(
        name="bad",
        steps=[
            Step(id="a", type="nope"),
            Step(id="a", type="shell", params={"cmd": "true"}),
            Step(id="c", type="shell", depends_on=["ghost"]),
        ],
    )
    problems = rb.validate()
    assert any("unknown type" in p for p in problems)
    assert any("duplicate step id" in p for p in problems)
    assert any("unknown step" in p for p in problems)


def test_runbook_compiles_to_spec_and_registry():
    spec, registry = _deploy_runbook().compile()
    assert set(spec.components) == {"set_v", "tests", "gate"}
    assert spec.flows[0].stages == ["set_v", "tests", "gate"]
    assert registry.has("tests")


def test_runner_executes_and_persists(tmp_path):
    store = RunStore(str(tmp_path / "runs.db"))
    runner = RunbookRunner(store=store)
    record = runner.run(_deploy_runbook(), goal="ship")
    assert record.passed
    assert [o.status for o in record.outcomes] == ["passed", "passed", "passed"]

    runs = store.list_runs()
    assert len(runs) == 1
    assert runs[0]["status"] == "passed"

    detail = store.get_run(record.run_id)
    assert detail["goal"] == "ship"
    assert [s["action"] for s in detail["steps"]] == ["set_v", "tests", "gate"]
    # shell output round-trips through the store as structured JSON.
    tests_step = next(s for s in detail["steps"] if s["action"] == "tests")
    assert tests_step["output"]["exit"] == 0
    store.close()


def test_runner_gates_on_failure_and_skips_downstream(tmp_path):
    rb = from_dict(
        {
            "name": "failing",
            "steps": [
                {"id": "boom", "type": "shell", "params": {"cmd": "false"}},
                {"id": "after", "type": "shell", "params": {"cmd": "echo nope"}},
            ],
        }
    )
    store = RunStore(str(tmp_path / "runs.db"))
    record = RunbookRunner(store=store).run(rb)
    assert not record.passed
    statuses = {o.action: o.status for o in record.outcomes}
    assert statuses == {"boom": "failed", "after": "skipped"}

    detail = store.get_run(record.run_id)
    assert detail["status"] == "failed"
    stats = store.stats()
    assert stats["by_status"]["failed"] == 1
    assert any(a["action"] == "boom" for a in stats["flaky_actions"])
    store.close()


def test_runner_continue_on_error(tmp_path):
    rb = from_dict(
        {
            "name": "tolerant",
            "steps": [
                {"id": "boom", "type": "shell", "params": {"cmd": "false"}, "continue_on_error": True},
                {"id": "after", "type": "shell", "params": {"cmd": "true"}},
            ],
        }
    )
    store = RunStore(str(tmp_path / "runs.db"))
    record = RunbookRunner(store=store).run(rb)
    statuses = {o.action: o.status for o in record.outcomes}
    assert statuses["boom"] == "failed"
    assert statuses["after"] == "passed"  # not skipped, because continue_on_error
    store.close()
