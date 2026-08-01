import json
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from agentflow.admin import handlers as _handlers  # noqa: F401 — register actions
from agentflow.admin.executor import AdminContext, execute
from agentflow.admin.registry import action_catalog, domains, list_actions
from agentflow.config import load_config
from agentflow.dashboard import serve
from agentflow.runbook import from_dict
from agentflow.runner import RunbookRunner
from agentflow.runstore import RunStore


def _ctx(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root)
    cfg.project_root = str(tmp_path)
    cfg.ensure_dirs()
    return AdminContext(config=cfg, store_path=str(tmp_path / "data" / "runs.db"))


def test_action_registry_covers_domains():
    items = list_actions()
    assert len(items) >= 20
    expected = {
        "config",
        "env",
        "spec",
        "harness",
        "agent",
        "orchestrator",
        "runbook",
        "runs",
        "dashboard",
        "setup",
    }
    assert expected <= set(domains())
    ids = {d.id for d in items}
    assert "config.show" in ids
    assert "runbook.execute" in ids
    assert "runs.delete" in ids


def test_execute_config_show(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    result = execute(ctx, "config.show", {})
    assert result.ok
    assert result.output["dashboard_port"] == 8000
    assert "deploy" in result.output["runbooks"]


def test_execute_env_show(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    result = execute(ctx, "env.show", {"keys": "HEALTH_CHECK_URL"})
    assert result.ok
    assert "HEALTH_CHECK_URL" in result.output


def test_execute_runbook_validate_by_path(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    rb_path = tmp_path / "ok.json"
    rb_path.write_text(
        '{"name":"ok","steps":[{"id":"a","type":"shell","params":{"cmd":"true"}}]}',
        encoding="utf-8",
    )
    result = execute(ctx, "runbook.validate", {"path": str(rb_path)})
    assert result.ok
    assert result.output["valid"] is True


def test_execute_runbook_validate_requires_one_source(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    result = execute(ctx, "runbook.validate", {})
    assert not result.ok
    assert "exactly one" in (result.error or "")


def test_execute_spec_lint(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    spec_path = Path(__file__).resolve().parent.parent / "specs" / "life_framework.txt"
    result = execute(ctx, "spec.lint", {"input": str(spec_path)})
    assert result.ok
    assert "component_count" in result.output


def test_execute_runs_stats_and_delete(tmp_path, monkeypatch):
    ctx = _ctx(tmp_path, monkeypatch)
    store = RunStore(ctx.store_abs)
    rb = from_dict({"name": "x", "steps": [{"id": "a", "type": "shell", "params": {"cmd": "true"}}]})
    record = RunbookRunner(store=store).run(rb)
    store.close()

    stats = execute(ctx, "runs.stats", {})
    assert stats.ok
    assert stats.output["total_runs"] >= 1

    deleted = execute(ctx, "runs.delete", {"id": record.run_id})
    assert deleted.ok
    assert deleted.output["deleted"] is True

    stats2 = execute(ctx, "runs.stats", {})
    assert stats2.output["total_runs"] == stats.output["total_runs"] - 1


def test_admin_cli_list_and_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, "-m", "agentflow", "admin", "list", "--domain", "config"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "config.show" in proc.stdout

    proc2 = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentflow",
            "admin",
            "run",
            "config.show",
            "--json",
            "--store",
            str(tmp_path / "data" / "runs.db"),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc2.returncode == 0, proc2.stderr
    payload = json.loads(proc2.stdout)
    assert payload["ok"] is True
    assert payload["action"] == "config.show"


def test_admin_http_routes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root)
    cfg.project_root = str(tmp_path)
    cfg.ensure_dirs()
    db = str(tmp_path / "data" / "runs.db")
    RunStore(db).close()

    httpd = serve(
        db,
        host="127.0.0.1",
        port=0,
        config=cfg,
        runbooks=cfg.runbooks,
        resolve_runbook=cfg.resolve,
    )
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        admin_html = urllib.request.urlopen(f"http://127.0.0.1:{port}/admin", timeout=5).read().decode()
        assert "<!doctype html>" in admin_html
        assert "config.show" in admin_html

        catalog = json.loads(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/admin/actions", timeout=5)
            .read()
            .decode()
        )
        assert "actions" in catalog
        assert len(catalog["actions"]) == len(action_catalog())

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/admin/execute",
            data=json.dumps({"action": "runs.stats", "params": {}}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        result = json.loads(urllib.request.urlopen(req, timeout=5).read().decode())
        assert result["ok"] is True
        assert result["action"] == "runs.stats"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
