"""Project configuration for agentflow.

Loads ``agentflow.toml`` (or ``agentflow.json``) from the project root so you
configure once and every command picks up the same store path, dashboard port,
runbooks, etc. A ``.env`` file in the project root is loaded on startup (stdlib
only); values already in the process environment are not overwritten.

Environment variables override file values:

- ``AGENTFLOW_CONFIG`` — path to a config file
- ``AGENTFLOW_STORE`` — SQLite run store path
- ``AGENTFLOW_DASHBOARD_HOST`` / ``AGENTFLOW_DASHBOARD_PORT``
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_ENV_LINE_RE = re.compile(
    r"""
    ^\s*
    (?P<key>[A-Za-z_][A-Za-z0-9_]*)
    \s*=\s*
    (?:
        '(?P<sq>[^']*)'
      | "(?P<dq>[^"]*)"
      | (?P<bare>[^\s#]+)
    )
    """,
    re.VERBOSE,
)


@dataclass
class Config:
    store_path: str = "data/runs.db"
    dashboard_title: str = "Ops Run History"
    dashboard_host: str = "0.0.0.0"
    dashboard_port: int = 8000
    dashboard_html: str = "dashboard.html"
    runbooks: dict[str, str] = field(default_factory=dict)
    spec_path: str = "specs/life_framework.txt"
    seed_on_setup: bool = True
    env_defaults: dict[str, str] = field(default_factory=dict)
    policy_path: str = ""
    auth_require: bool = False
    auth_api_keys: list[str] = field(default_factory=list)
    persist_harness: bool = True
    config_path: str | None = None
    project_root: str = "."

    def resolve(self, relative: str) -> str:
        """Resolve a path relative to the project root."""
        path = Path(relative)
        if path.is_absolute():
            return str(path)
        return str(Path(self.project_root) / path)

    def store_abs(self) -> str:
        return self.resolve(self.store_path)

    def dashboard_html_abs(self) -> str:
        return self.resolve(self.dashboard_html)

    def ensure_dirs(self) -> None:
        """Create parent directories for the store and dashboard output."""
        Path(self.store_abs()).parent.mkdir(parents=True, exist_ok=True)
        html_parent = Path(self.dashboard_html_abs()).parent
        if str(html_parent) not in ("", "."):
            html_parent.mkdir(parents=True, exist_ok=True)


def find_project_root(start: Path | None = None) -> Path:
    """Walk upward until we find agentflow.toml or pyproject.toml."""
    current = (start or Path.cwd()).resolve()
    for directory in [current, *current.parents]:
        if (directory / "agentflow.toml").is_file():
            return directory
        if (directory / "agentflow.json").is_file():
            return directory
        if (directory / "pyproject.toml").is_file() and (directory / "agentflow").is_dir():
            return directory
    return current


def _find_config_file(root: Path) -> Path | None:
    if os.environ.get("AGENTFLOW_CONFIG"):
        path = Path(os.environ["AGENTFLOW_CONFIG"]).resolve()
        return path if path.is_file() else None
    for candidate in (
        root / "agentflow.toml",
        root / ".agentflow" / "config.toml",
        root / "agentflow.json",
        root / ".agentflow" / "config.json",
    ):
        if candidate.is_file():
            return candidate
    return None


def _load_file(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        import tomllib

        return tomllib.loads(text)
    return json.loads(text)


def _section(data: dict[str, Any], key: str) -> dict[str, Any]:
    raw = data.get(key, {})
    return raw if isinstance(raw, dict) else {}


def load_dotenv(path: str | Path, *, override: bool = False) -> list[str]:
    """Load KEY=VALUE pairs from a dotenv file into ``os.environ``.

    Returns the list of keys that were set. Existing environment values are kept
    unless ``override`` is true. Lines starting with ``#`` and blank lines are
    ignored. Supports single- and double-quoted values.
    """
    dotenv_path = Path(path)
    if not dotenv_path.is_file():
        return []

    loaded: list[str] = []
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _ENV_LINE_RE.match(line)
        if not match:
            continue
        key = match.group("key")
        value = match.group("sq")
        if value is None:
            value = match.group("dq")
        if value is None:
            value = match.group("bare") or ""
        if not override and key in os.environ:
            continue
        os.environ[key] = value
        loaded.append(key)
    return loaded


def apply_env_defaults(defaults: dict[str, str]) -> list[str]:
    """Set default env vars from config when not already present."""
    applied: list[str] = []
    for key, value in defaults.items():
        if key not in os.environ and value:
            os.environ[key] = str(value)
            applied.append(key)
    return applied


def bootstrap(start_dir: str | Path | None = None) -> Config:
    """Load ``.env``, configuration, and apply ``[env]`` defaults."""
    root = find_project_root(Path(start_dir) if start_dir else None)
    load_dotenv(root / ".env")
    cfg = load_config(root)
    apply_env_defaults(cfg.env_defaults)
    return cfg


def load_config(start_dir: str | Path | None = None) -> Config:
    """Load configuration, applying environment overrides."""
    root = find_project_root(Path(start_dir) if start_dir else None)
    path = _find_config_file(root)
    data: dict[str, Any] = _load_file(path) if path else {}

    store = _section(data, "store")
    dash = _section(data, "dashboard")
    spec = _section(data, "spec")
    setup = _section(data, "setup")
    env_section = _section(data, "env")
    policy = _section(data, "policy")
    auth = _section(data, "auth")
    runbooks = data.get("runbooks", {})
    if not isinstance(runbooks, dict):
        runbooks = {}

    cfg = Config(
        store_path=str(store.get("path", "data/runs.db")),
        dashboard_title=str(dash.get("title", "Ops Run History")),
        dashboard_host=str(dash.get("host", "0.0.0.0")),
        dashboard_port=int(dash.get("port", 8000)),
        dashboard_html=str(dash.get("html", "dashboard.html")),
        runbooks={str(k): str(v) for k, v in runbooks.items()},
        spec_path=str(spec.get("path", data.get("spec", "specs/life_framework.txt"))),
        seed_on_setup=bool(setup.get("seed", True)),
        env_defaults={str(k): str(v) for k, v in env_section.items()},
        policy_path=str(policy.get("path", "")),
        auth_require=bool(auth.get("require", False)),
        auth_api_keys=[str(k) for k in auth.get("api_keys", []) if k],
        persist_harness=bool(setup.get("persist_harness", True)),
        config_path=str(path) if path else None,
        project_root=str(root),
    )

    if os.environ.get("AGENTFLOW_STORE"):
        cfg.store_path = os.environ["AGENTFLOW_STORE"]
    if os.environ.get("AGENTFLOW_DASHBOARD_HOST"):
        cfg.dashboard_host = os.environ["AGENTFLOW_DASHBOARD_HOST"]
    if os.environ.get("AGENTFLOW_DASHBOARD_PORT"):
        cfg.dashboard_port = int(os.environ["AGENTFLOW_DASHBOARD_PORT"])
    return cfg
