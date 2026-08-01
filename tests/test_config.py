from pathlib import Path

from agentflow.config import Config, find_project_root, load_config


def test_load_config_from_toml():
    root = find_project_root(Path(__file__).resolve().parent.parent)
    cfg = load_config(root)
    assert cfg.config_path is not None
    assert cfg.config_path.endswith("agentflow.toml")
    assert cfg.store_path == "data/runs.db"
    assert cfg.dashboard_port == 8000
    assert cfg.dashboard_host == "127.0.0.1"
    assert cfg.policy_path.endswith("examples/policies/default.toml")
    assert cfg.persist_harness is True
    assert "deploy" in cfg.runbooks
    assert isinstance(cfg.env_defaults, dict)
    assert cfg.resolve("examples/deploy_runbook.json").endswith("deploy_runbook.json")


def test_config_resolve_and_ensure_dirs(tmp_path, monkeypatch):
    cfg = Config(
        store_path="data/runs.db",
        dashboard_html="out/dashboard.html",
        project_root=str(tmp_path),
    )
    cfg.ensure_dirs()
    assert (tmp_path / "data").is_dir()
    assert (tmp_path / "out").is_dir()
    assert cfg.store_abs() == str(tmp_path / "data" / "runs.db")
