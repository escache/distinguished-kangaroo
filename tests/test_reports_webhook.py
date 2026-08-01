from agentflow.context import RunContext
from agentflow.reports import run_to_json, run_to_markdown
from agentflow.runbook import Step
from agentflow.steptypes import build_webhook, resolve_template, resolve_value


def test_env_and_template_resolution():
    ctx = RunContext()
    ctx.set("declare", {"service": "api", "severity": "SEV1"})
    assert resolve_value(ctx, "$env:PATH")  # non-empty on any unix
    assert resolve_template(ctx, "svc={{declare.service}} sev={{declare.severity}}") == "svc=api sev=SEV1"


def test_webhook_dry_run_without_url():
    ctx = RunContext()
    ctx.set("_run", {"id": "abc123"})
    step = Step(
        id="notify",
        type="webhook",
        params={"format": "slack", "message": "hello {{_run.id}}"},
    )
    result = build_webhook(step)(ctx)
    assert result.ok
    assert result.output["dry_run"] is True
    assert "abc123" in result.output["payload"]["text"]


def test_webhook_posts_when_url_provided():
    ctx = RunContext()
    calls = {}

    def fake_opener(url, method, headers, data, timeout):
        calls["url"] = url
        calls["data"] = data.decode()
        return 200, "ok", {}

    step = Step(id="n", type="webhook", params={"url": "http://hooks.example", "message": "ping"})
    result = build_webhook(step, opener=fake_opener)(ctx)
    assert result.ok
    assert calls["url"] == "http://hooks.example"


def test_run_report_markdown():
    run = {
        "id": "r1",
        "runbook": "deploy",
        "goal": "ship",
        "status": "passed",
        "started_at": 1_700_000_000.0,
        "finished_at": 1_700_000_001.0,
        "duration_s": 1.0,
        "steps": [
            {"seq": 0, "action": "build", "type": "shell", "status": "passed", "attempts": 1, "output": {"exit": 0}},
        ],
    }
    md = run_to_markdown(run)
    assert "# Run audit report" in md
    assert "`build`" in md
    assert run_to_json(run).startswith("{")
