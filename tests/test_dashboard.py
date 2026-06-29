import threading
import tomllib
import urllib.request

from agentflow.dashboard import render_html, serve, write_html
from agentflow.runbook import from_dict
from agentflow.runner import RunbookRunner
from agentflow.runstore import RunStore


def _store_with_runs(path):
    store = RunStore(path)
    runner = RunbookRunner(store=store)
    ok = from_dict({"name": "ok_rb", "steps": [{"id": "a", "type": "shell", "params": {"cmd": "true"}}]})
    bad = from_dict({"name": "bad_rb", "steps": [{"id": "b", "type": "shell", "params": {"cmd": "false"}}]})
    runner.run(ok, goal="green")
    runner.run(bad, goal="red")
    return store


def test_render_empty_store():
    store = RunStore(":memory:")
    html = render_html(store)
    assert "No runs recorded" in html
    assert "<!doctype html>" in html
    store.close()


def test_render_shows_runs_steps_and_flaky(tmp_path):
    store = _store_with_runs(str(tmp_path / "runs.db"))
    html = render_html(store, title="My Runs")
    assert "My Runs" in html
    assert "ok_rb" in html and "bad_rb" in html
    assert "badge passed" in html and "badge failed" in html
    assert "<code>a</code>" in html  # step action rendered
    assert "Flaky actions" in html  # the failing step shows up
    store.close()


def test_html_escaping(tmp_path):
    store = RunStore(str(tmp_path / "runs.db"))
    rb = from_dict({"name": "x<script>", "steps": [{"id": "s", "type": "shell", "params": {"cmd": "true"}}]})
    RunbookRunner(store=store).run(rb)
    html = render_html(store)
    assert "<script>" not in html.split("<style>")[1]  # not injected into body
    assert "x&lt;script&gt;" in html
    store.close()


def test_write_html_file(tmp_path):
    store = _store_with_runs(str(tmp_path / "runs.db"))
    out = tmp_path / "dash.html"
    write_html(store, str(out))
    assert out.exists()
    assert "Runs" in out.read_text()
    store.close()


def test_live_server_serves_html_and_json(tmp_path):
    db = str(tmp_path / "runs.db")
    _store_with_runs(db).close()

    httpd = serve(db, host="127.0.0.1", port=0)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        html = urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read().decode()
        assert "<!doctype html>" in html and "ok_rb" in html

        body = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/runs", timeout=5).read().decode()
        assert '"runs"' in body and '"stats"' in body
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_live_server_exposes_runbooks(tmp_path):
    rb_path = tmp_path / "incident.toml"
    rb_path.write_text(
        'name = "incident"\n\n[[steps]]\nid = "a"\ntype = "shell"\n\n[steps.params]\ncmd = "true"\n',
        encoding="utf-8",
    )
    db = str(tmp_path / "runs.db")
    RunStore(db).close()
    httpd = serve(
        db,
        host="127.0.0.1",
        port=0,
        runbooks={"incident": str(rb_path)},
        resolve_runbook=lambda rel: rel,
    )
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        payload = tomllib.loads(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/runbooks/incident", timeout=5)
            .read()
            .decode()
        )
        assert payload["name"] == "incident"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
