"""Tests for dashboard auth."""

from __future__ import annotations

import json
import threading
from http.server import HTTPServer

from agentflow.auth import AuthConfig, auth_from_config
from agentflow.config import Config
from agentflow.dashboard import make_handler


def test_auth_config_accepts_bearer():
    auth = AuthConfig(require_auth=True, api_keys=["secret-key"])
    ok, _ = auth.authorize({"Authorization": "Bearer secret-key"})
    assert ok
    ok, msg = auth.authorize({})
    assert not ok
    assert "missing" in msg


def test_admin_route_requires_key_when_enabled(tmp_path):
    store = tmp_path / "runs.db"
    cfg = Config(auth_require=True, auth_api_keys=["test-key"])
    cfg._auth = auth_from_config(cfg)  # type: ignore[attr-defined]
    handler = make_handler(str(store), "test", config=cfg)
    httpd = HTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        import urllib.request

        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/admin/actions")
        try:
            urllib.request.urlopen(req)
            assert False, "expected 401"
        except Exception as exc:
            assert "401" in str(exc)

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/admin/actions",
            headers={"Authorization": "Bearer test-key"},
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
            assert "actions" in data
    finally:
        httpd.shutdown()
        thread.join(timeout=2)
