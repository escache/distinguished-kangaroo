from agentflow.context import RunContext
from agentflow.runbook import Step
from agentflow.steptypes import build_check, build_http, build_process, build_set, build_shell, resolve_ref


def test_set_step_writes_values():
    ctx = RunContext()
    step = Step(id="s", type="set", params={"values": {"version": "1.0", "env": "prod"}})
    result = build_set(step)(ctx)
    assert result.ok
    assert ctx.get("version") == "1.0"
    assert ctx.get("env") == "prod"


def test_shell_step_captures_output_and_exit():
    ctx = RunContext()
    step = Step(id="echo", type="shell", params={"cmd": "echo hello"})
    result = build_shell(step)(ctx)
    assert result.ok
    assert result.output["exit"] == 0
    assert "hello" in result.output["stdout"]
    assert ctx.get("echo")["stdout"].strip() == "hello"


def test_shell_step_nonzero_exit_fails():
    ctx = RunContext()
    step = Step(id="bad", type="shell", params={"cmd": "exit 3"})
    result = build_shell(step)(ctx)
    assert not result.ok
    assert result.output["exit"] == 3


def test_resolve_ref_dotted_path():
    ctx = RunContext()
    ctx.set("build", {"exit": 0, "nested": {"x": 5}})
    assert resolve_ref(ctx, "build.exit") == 0
    assert resolve_ref(ctx, "$build.nested.x") == 5
    assert resolve_ref(ctx, "missing.key") is None
    assert resolve_ref(ctx, 42) == 42


def test_check_step_passes_and_fails():
    ctx = RunContext()
    ctx.set("run", {"exit": 0, "stdout": "all good"})
    ok_step = Step(id="c1", type="check", params={"ref": "run.exit", "op": "equals", "value": 0})
    assert build_check(ok_step)(ctx).ok

    bad_step = Step(
        id="c2",
        type="check",
        params={"assertions": [
            {"ref": "run.exit", "op": "equals", "value": 0},
            {"ref": "run.stdout", "op": "contains", "value": "nope"},
        ]},
    )
    result = build_check(bad_step)(ctx)
    assert not result.ok
    assert "nope" in result.error


def test_http_step_with_injected_opener():
    ctx = RunContext()
    calls = {}

    def fake_opener(url, method, headers, data, timeout):
        calls["url"] = url
        return 200, '{"ok": true}', {"Content-Type": "application/json"}

    step = Step(id="ping", type="http", params={"url": "http://svc/health"})
    result = build_http(step, opener=fake_opener)(ctx)
    assert result.ok
    assert result.output["status"] == 200
    assert calls["url"] == "http://svc/health"


def test_http_step_bad_status_fails():
    ctx = RunContext()

    def fake_opener(url, method, headers, data, timeout):
        return 503, "down", {}

    step = Step(id="ping", type="http", params={"url": "http://svc"})
    result = build_http(step, opener=fake_opener)(ctx)
    assert not result.ok
    assert result.output["status"] == 503


def test_http_step_env_ref_dry_runs_when_unset(monkeypatch):
    monkeypatch.delenv("HEALTH_CHECK_URL", raising=False)
    ctx = RunContext()
    step = Step(id="health", type="http", params={"url": "$env:HEALTH_CHECK_URL", "expect_status": 200})
    result = build_http(step)(ctx)
    assert result.ok
    assert result.output["dry_run"] is True
    assert result.output["status"] == 200


def test_build_process_unknown_type():
    step = Step(id="x", type="does_not_exist")
    try:
        build_process(step)
    except ValueError:
        return
    raise AssertionError("expected ValueError for unknown step type")
