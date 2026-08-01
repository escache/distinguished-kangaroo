import threading
from pathlib import Path

import pytest
import urllib.request

from agentflow.dashboard import serve
from agentflow.runbook import fetch_text, is_remote_source, load, load_path, parse_text
from agentflow.runstore import RunStore


SAMPLE = {
    "name": "remote_demo",
    "steps": [
        {"id": "ping", "type": "shell", "name": "Say hello", "params": {"cmd": "echo remote-ok"}},
        {"id": "gate", "type": "check", "params": {"ref": "ping.exit", "op": "equals", "value": 0}},
    ],
}


def test_is_remote_source():
    assert is_remote_source("http://127.0.0.1:8000/api/runbooks/deploy")
    assert not is_remote_source("examples/deploy_runbook.json")


def test_load_runbook_from_http(tmp_path):
    import json

    rb_path = tmp_path / "demo.json"
    rb_path.write_text(json.dumps(SAMPLE), encoding="utf-8")
    db = str(tmp_path / "runs.db")
    RunStore(db).close()

    httpd = serve(
        db,
        host="127.0.0.1",
        port=0,
        runbooks={"demo": str(rb_path)},
        resolve_runbook=lambda rel: rel,
    )
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        import json as json_mod

        manifest = json_mod.loads(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/runbooks", timeout=5).read().decode()
        )
        assert manifest["runbooks"]["demo"] == "/api/runbooks/demo"

        url = f"http://127.0.0.1:{port}/api/runbooks/demo"
        text = fetch_text(url)
        runbook = load(url)
        assert runbook.name == "remote_demo"
        assert len(runbook.steps) == 2
        assert "remote-ok" in text
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_load_path_local_roundtrip(tmp_path):
    import json

    path = tmp_path / "local.json"
    path.write_text(json.dumps(SAMPLE), encoding="utf-8")
    runbook = load_path(str(path))
    assert runbook.name == "remote_demo"


def test_fetch_text_http_error(tmp_path):
    db = str(tmp_path / "runs.db")
    RunStore(db).close()
    httpd = serve(db, host="127.0.0.1", port=0, runbooks={}, resolve_runbook=lambda rel: rel)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with pytest.raises(ValueError, match="HTTP 404"):
            fetch_text(f"http://127.0.0.1:{port}/api/runbooks/missing")
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
