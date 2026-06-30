"""Render the run store as a self-contained HTML dashboard.

This is the system-of-record made visible: a single HTML page (inline CSS, no
external assets, no dependencies) showing run history, per-step detail, durations,
and reliability stats. It can be written to a file or served live via the stdlib
``http.server``.
"""

from __future__ import annotations

import html
import json
from typing import Any

from .runstore import RunStore

_CSS = """
:root {
  --bg: #0d1117; --panel: #161b22; --border: #30363d; --text: #e6edf3;
  --muted: #8b949e; --pass: #2ea043; --fail: #f85149; --skip: #8b949e;
  --accent: #58a6ff;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
header { padding: 24px 32px; border-bottom: 1px solid var(--border); }
h1 { margin: 0; font-size: 20px; }
.sub { color: var(--muted); margin-top: 4px; }
main { padding: 24px 32px; max-width: 1100px; margin: 0 auto; }
.cards { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 28px; }
.card { background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
  padding: 16px 20px; min-width: 130px; }
.card .n { font-size: 26px; font-weight: 600; }
.card .l { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
h2 { font-size: 15px; color: var(--muted); text-transform: uppercase;
  letter-spacing: .05em; margin: 28px 0 12px; }
table { width: 100%; border-collapse: collapse; background: var(--panel);
  border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid var(--border); }
th { color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; }
tr:last-child td { border-bottom: none; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 12px;
  font-weight: 600; }
.passed { background: rgba(46,160,67,.15); color: var(--pass); }
.failed { background: rgba(248,81,73,.15); color: var(--fail); }
.running { background: rgba(88,166,255,.15); color: var(--accent); }
.skipped { background: rgba(139,148,158,.15); color: var(--skip); }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
details { background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
  margin-bottom: 10px; padding: 4px 14px; }
summary { cursor: pointer; padding: 8px 0; display: flex; gap: 12px; align-items: center; }
summary .mono { color: var(--accent); }
.steps { margin: 8px 0 14px; }
.step { display: flex; gap: 12px; align-items: baseline; padding: 6px 0;
  border-top: 1px dashed var(--border); }
.step .err { color: var(--fail); font-size: 12px; }
.empty { color: var(--muted); padding: 40px; text-align: center; }
.bar { height: 8px; background: var(--border); border-radius: 4px; overflow: hidden; max-width: 240px; }
.bar > span { display: block; height: 100%; background: var(--fail); }
footer { color: var(--muted); padding: 20px 32px; border-top: 1px solid var(--border);
  font-size: 12px; }
"""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _badge(status: str) -> str:
    cls = status if status in ("passed", "failed", "running", "skipped") else "skipped"
    return f'<span class="badge {cls}">{_esc(status)}</span>'


def _dur(value: Any) -> str:
    return f"{value}s" if value is not None else "—"


def _step_row(step: dict) -> str:
    err = ""
    if step.get("error"):
        err = f'<span class="err">{_esc(step["error"])}</span>'
    type_ = step.get("type") or ""
    return (
        '<div class="step">'
        f"{_badge(step['status'])}"
        f"<code>{_esc(step['action'])}</code>"
        f'<span style="color:var(--muted)">{_esc(type_)}</span>'
        f'<span style="color:var(--muted)">x{step.get("attempts", 0)}</span>'
        f"{err}"
        "</div>"
    )


def _integrity_badge(run: dict) -> str:
    integrity = run.get("integrity")
    if not integrity:
        return ""
    if integrity.get("ok"):
        title = f"Hash chain verified · head {integrity.get('head', '')[:16]}…"
        return f'<span class="badge passed" title="{_esc(title)}">verified</span>'
    detail = integrity.get("reason", "chain broken")
    return f'<span class="badge failed" title="{_esc(detail)}">tampered</span>'


def _run_block(run: dict) -> str:
    steps_html = "".join(_step_row(s) for s in run.get("steps", []))
    goal = f'<span style="color:var(--muted)">{_esc(run["goal"])}</span>' if run.get("goal") else ""
    return (
        "<details>"
        "<summary>"
        f"{_badge(run['status'])}"
        f"{_integrity_badge(run)}"
        f'<code class="mono">{_esc(run["id"])}</code>'
        f"<strong>{_esc(run['runbook'])}</strong>"
        f'<span style="color:var(--muted)">{_dur(run.get("duration_s"))}</span>'
        f"{goal}"
        "</summary>"
        f'<div class="steps">{steps_html or "<em>no steps</em>"}</div>'
        "</details>"
    )


def render_html(store: RunStore, title: str = "agentflow runs", limit: int = 200, live: bool = False) -> str:
    runs = store.list_runs(limit=limit)
    detailed = [store.get_run(r["id"]) or r for r in runs]
    stats = store.stats()
    by_status = stats.get("by_status", {})

    cards = "".join(
        f'<div class="card"><div class="n">{_esc(v)}</div>'
        f'<div class="l">{_esc(k)}</div></div>'
        for k, v in (
            [("total runs", stats.get("total_runs", 0))]
            + sorted(by_status.items())
        )
    )

    if detailed:
        runs_html = "".join(_run_block(r) for r in detailed)
    else:
        runs_html = '<div class="empty">No runs recorded yet.</div>'

    flaky = stats.get("flaky_actions", [])
    if flaky:
        max_f = max(f["failures"] for f in flaky) or 1
        rows = "".join(
            "<tr>"
            f"<td><code>{_esc(f['action'])}</code></td>"
            f"<td>{_esc(f['failures'])} / {_esc(f['runs'])}</td>"
            f'<td><div class="bar"><span style="width:{int(100*f["failures"]/max_f)}%"></span></div></td>'
            "</tr>"
            for f in flaky
        )
        flaky_html = (
            "<h2>Flaky actions</h2>"
            "<table><tr><th>Action</th><th>Failures / runs</th><th></th></tr>"
            f"{rows}</table>"
        )
    else:
        flaky_html = ""

    refresh = ""
    admin_link = '<a href="/admin" style="color:var(--accent);margin-left:12px">Admin</a>' if live else ""
    if live:
        refresh = (
            '<script>setInterval(()=>fetch("/api/runs").then(()=>location.reload()), 5000);</script>'
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title><style>{_CSS}</style>{refresh}</head>
<body>
<header><h1>{_esc(title)}</h1>
<div class="sub">Persisted, queryable run history &middot; the system-of-record{admin_link}</div></header>
<main>
<div class="cards">{cards}</div>
<h2>Runs</h2>
{runs_html}
{flaky_html}
</main>
<footer>Generated by agentflow &middot; {_esc(stats.get("total_runs", 0))} runs in store</footer>
</body></html>"""


def write_html(store: RunStore, path: str, title: str = "agentflow runs") -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(render_html(store, title=title))


def make_handler(
    store_path: str,
    title: str,
    *,
    runbooks: dict[str, str] | None = None,
    resolve_runbook=None,
    config=None,
    admin_title: str = "agentflow admin",
):
    """Build a request handler that re-reads the store on every request.

    A fresh :class:`RunStore` per request keeps it safe to view while runs are
    being written by another process.

    When *runbooks* and *resolve_runbook* are provided, ``GET /api/runbooks``
    lists configured runbooks and ``GET /api/runbooks/<name>`` returns JSON.

    When *config* is provided, ``/admin`` and ``/api/admin/*`` expose the
    full action control plane.
    """
    from http.server import BaseHTTPRequestHandler
    from urllib.parse import unquote

    from .admin.executor import AdminContext, execute
    from .admin.registry import action_catalog, domains
    from .admin.ui import render_admin_html

    runbooks = runbooks or {}

    class DashboardHandler(BaseHTTPRequestHandler):
        def _send(self, body: bytes, content_type: str, *, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, payload: Any, *, status: int = 200) -> None:
            self._send(json.dumps(payload, indent=2).encode(), "application/json", status=status)

        def _read_json_body(self) -> dict:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            return data if isinstance(data, dict) else {}

        def _admin_ctx(self) -> AdminContext:
            if config is None:
                raise RuntimeError("admin routes require config")
            return AdminContext(config=config, store_path=store_path)

        def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
            store = RunStore(store_path)
            try:
                path = self.path.split("?", 1)[0].rstrip("/") or "/"
                if path == "/admin" and config is not None:
                    self._send(
                        render_admin_html(title=admin_title).encode(),
                        "text/html; charset=utf-8",
                    )
                    return
                if path == "/api/admin/actions" and config is not None:
                    self._send_json({"domains": domains(), "actions": action_catalog()})
                    return
                if path == "/api/runbooks":
                    manifest = {name: f"/api/runbooks/{name}" for name in sorted(runbooks)}
                    self._send_json({"runbooks": manifest})
                    return
                if path.startswith("/api/runbooks/"):
                    name = unquote(path[len("/api/runbooks/") :])
                    if not name or name not in runbooks:
                        self._send_json({"error": f"unknown runbook {name!r}"}, status=404)
                        return
                    if resolve_runbook is None:
                        self._send_json({"error": "runbooks not configured"}, status=503)
                        return
                    try:
                        runbook_path = resolve_runbook(runbooks[name])
                        with open(runbook_path, "r", encoding="utf-8") as handle:
                            payload = json.load(handle)
                    except FileNotFoundError:
                        self._send_json({"error": f"runbook file missing for {name!r}"}, status=404)
                        return
                    self._send_json(payload)
                    return
                if path in ("/api/runs", "/api"):
                    payload = {
                        "stats": store.stats(),
                        "runs": [store.get_run(r["id"]) for r in store.list_runs()],
                    }
                    self._send_json(payload)
                    return
                self._send(
                    render_html(store, title=title, live=True).encode(),
                    "text/html; charset=utf-8",
                )
            finally:
                store.close()

        def do_POST(self) -> None:  # noqa: N802 (stdlib naming)
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            if path != "/api/admin/execute" or config is None:
                self._send_json({"error": "not found"}, status=404)
                return
            try:
                body = self._read_json_body()
                action_id = body.get("action", "")
                params = body.get("params") or {}
                result = execute(self._admin_ctx(), action_id, params)
                status = 200 if result.ok else 422
                self._send_json(result.to_dict(), status=status)
            except json.JSONDecodeError as exc:
                self._send_json({"ok": False, "error": f"invalid JSON: {exc}"}, status=400)

        def log_message(self, *args) -> None:  # silence default stderr logging
            pass

    return DashboardHandler


def serve(
    store_path: str,
    host: str = "127.0.0.1",
    port: int = 8000,
    title: str = "agentflow runs",
    *,
    runbooks: dict[str, str] | None = None,
    resolve_runbook=None,
    config=None,
    admin_title: str = "agentflow admin",
):
    """Serve a live dashboard until interrupted. Returns the server (for tests)."""
    from http.server import HTTPServer

    handler = make_handler(
        store_path,
        title,
        runbooks=runbooks,
        resolve_runbook=resolve_runbook,
        config=config,
        admin_title=admin_title,
    )
    return HTTPServer((host, port), handler)
