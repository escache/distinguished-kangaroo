import os
from pathlib import Path

from agentflow.config import apply_env_defaults, bootstrap, load_dotenv
from agentflow.context import RunContext
from agentflow.runbook import Step
from agentflow.steptypes import build_http


def test_load_dotenv_sets_unset_keys(tmp_path, monkeypatch):
    monkeypatch.delenv("AF_TEST_KEY", raising=False)
    dotenv = tmp_path / ".env"
    dotenv.write_text("AF_TEST_KEY=from_file\nAF_OTHER=second\n", encoding="utf-8")
    loaded = load_dotenv(dotenv)
    assert "AF_TEST_KEY" in loaded
    assert os.environ["AF_TEST_KEY"] == "from_file"


def test_load_dotenv_does_not_override_existing(tmp_path, monkeypatch):
    monkeypatch.setenv("AF_TEST_KEY", "from_shell")
    dotenv = tmp_path / ".env"
    dotenv.write_text("AF_TEST_KEY=from_file\n", encoding="utf-8")
    load_dotenv(dotenv)
    assert os.environ["AF_TEST_KEY"] == "from_shell"


def test_apply_env_defaults_only_when_unset(monkeypatch):
    monkeypatch.delenv("AF_DEFAULTED", raising=False)
    monkeypatch.setenv("AF_PRESENT", "yes")
    applied = apply_env_defaults({"AF_DEFAULTED": "value", "AF_PRESENT": "no"})
    assert applied == ["AF_DEFAULTED"]
    assert os.environ["AF_DEFAULTED"] == "value"
    assert os.environ["AF_PRESENT"] == "yes"


def test_bootstrap_loads_dotenv_from_project_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    (tmp_path / "agentflow.toml").write_text("[store]\npath='data/runs.db'\n", encoding="utf-8")
    (tmp_path / ".env").write_text("BOOTSTRAP_VAR=loaded\n", encoding="utf-8")
    monkeypatch.delenv("BOOTSTRAP_VAR", raising=False)
    cfg = bootstrap(tmp_path)
    assert os.environ["BOOTSTRAP_VAR"] == "loaded"
    assert cfg.project_root == str(tmp_path)


def test_http_dry_run_without_url(monkeypatch):
    monkeypatch.delenv("HEALTH_CHECK_URL", raising=False)
    ctx = RunContext()
    step = Step(id="health", type="http", params={"url": "$env:HEALTH_CHECK_URL", "expect_status": 200})
    result = build_http(step)(ctx)
    assert result.ok
    assert result.output["dry_run"] is True
    assert result.output["status"] == 200
    assert ctx.get("health")["status"] == 200


def test_http_dry_run_explicit_flag():
    ctx = RunContext()
    step = Step(
        id="ping",
        type="http",
        params={"url": "http://example/health", "dry_run": True, "expect_status": 200},
    )
    result = build_http(step)(ctx)
    assert result.ok
    assert result.output["dry_run"] is True
    assert result.output["status"] == 200
