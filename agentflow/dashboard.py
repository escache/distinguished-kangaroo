"""Render the run store as a self-contained HTML dashboard.

This is the system-of-record made visible: a single HTML page (inline CSS, no
external assets, no dependencies) showing run history, per-step detail, durations,
and reliability stats. It can be written to a file or served live via the stdlib
``http.server``.
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Any

from .runstore import RunStore

_CSS = """
:root {
  --bg: #0d1117; --panel: #161b22; --panel2: #1c2430; --border: #30363d;
  --text: #e6edf3; --muted: #8b949e; --pass: #3fb950; --fail: #f85149;
  --skip: #8b949e; --accent: #58a6ff; --warn: #d29922;
  --shadow: 0 1px 0 rgba(0,0,0,.2), 0 8px 24px rgba(0,0,0,.12);
}
* { box-sizing: border-box; }
body { margin: 0; background: radial-gradient(1200px 600px at 70% -10%, #15203044, transparent), var(--bg);
  color: var(--text); font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  -webkit-font-smoothing: antialiased; }
header { padding: 22px 32px; border-bottom: 1px solid var(--border);
  display: flex; align-items: center; gap: 16px; background: rgba(13,17,23,.6); }
header .brand { display: flex; align-items: center; gap: 12px; }
.logo { width: 30px; height: 30px; border-radius: 8px; flex: none;
  background: linear-gradient(135deg, var(--accent), #1f6feb); display: grid; place-items: center;
  color: #06101f; font-weight: 800; font-size: 15px; box-shadow: var(--shadow); }
h1 { margin: 0; font-size: 19px; letter-spacing: .2px; }
.sub { color: var(--muted); margin-top: 2px; font-size: 12.5px; }
header .spacer { flex: 1; }
header a.adminlink { color: var(--accent); text-decoration: none; font-size: 13px;
  border: 1px solid var(--border); border-radius: 8px; padding: 7px 12px; }
header a.adminlink:hover { border-color: var(--accent); }
main { padding: 24px 32px 48px; max-width: 1140px; margin: 0 auto; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 14px; margin-bottom: 26px; }
.card { background: linear-gradient(180deg, var(--panel2), var(--panel)); border: 1px solid var(--border);
  border-radius: 12px; padding: 14px 18px; box-shadow: var(--shadow); position: relative; overflow: hidden; }
.card::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
  background: var(--muted); opacity: .8; }
.card.ok::before { background: var(--pass); }
.card.bad::before { background: var(--fail); }
.card.accent::before { background: var(--accent); }
.card.warn::before { background: var(--warn); }
.card .n { font-size: 28px; font-weight: 700; letter-spacing: -.5px; }
.card .l { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; margin-top: 2px; }
.card .hint { color: var(--muted); font-size: 11px; margin-top: 6px; }
h2 { font-size: 13px; color: var(--muted); text-transform: uppercase;
  letter-spacing: .06em; margin: 26px 0 12px; }
table { width: 100%; border-collapse: collapse; background: var(--panel);
  border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid var(--border); }
th { color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; }
tr:last-child td { border-bottom: none; }
.badge { display: inline-flex; align-items: center; gap: 4px; padding: 2px 9px;
  border-radius: 20px; font-size: 11.5px; font-weight: 600; white-space: nowrap; }
.passed { background: rgba(63,185,80,.16); color: var(--pass); }
.failed { background: rgba(248,81,73,.16); color: var(--fail); }
.running { background: rgba(88,166,255,.16); color: var(--accent); }
.skipped { background: rgba(139,148,158,.16); color: var(--skip); }
.badge.verified { background: rgba(63,185,80,.13); color: var(--pass); border: 1px solid rgba(63,185,80,.4); }
.badge.tampered { background: rgba(248,81,73,.16); color: var(--fail); border: 1px solid rgba(248,81,73,.55);
  animation: pulse 2s ease-in-out infinite; }
@keyframes pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(248,81,73,.0); } 50% { box-shadow: 0 0 0 4px rgba(248,81,73,.12); } }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
details { background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
  margin-bottom: 10px; padding: 2px 16px; box-shadow: var(--shadow); }
details[open] { border-color: #3d4756; }
details.tampered { border-color: rgba(248,81,73,.5); }
summary { cursor: pointer; padding: 12px 0; display: flex; gap: 12px; align-items: center;
  list-style: none; }
summary::-webkit-details-marker { display: none; }
summary::before { content: "▸"; color: var(--muted); transition: transform .15s; flex: none; }
details[open] summary::before { transform: rotate(90deg); }
summary .mono { color: var(--accent); font-size: 13px; }
summary .rb { font-weight: 600; }
summary .goal { color: var(--muted); font-size: 12.5px; }
summary .right { margin-left: auto; display: flex; gap: 12px; align-items: center; color: var(--muted); font-size: 12px; }
.runmeta { display: flex; flex-wrap: wrap; gap: 18px; padding: 4px 0 12px;
  color: var(--muted); font-size: 12px; border-top: 1px dashed var(--border); }
.runmeta b { color: var(--text); font-weight: 600; }
.runmeta .chain { font-family: ui-monospace, monospace; color: var(--accent); }
.steptable { width: 100%; border-collapse: collapse; margin: 0 0 14px; background: transparent; border: none; }
.steptable td { border: none; border-top: 1px dashed var(--border); padding: 7px 8px; vertical-align: top; font-size: 13px; }
.steptable tr:first-child td { border-top: none; }
.steptable .seq { color: var(--muted); width: 28px; }
.steptable .ty { color: var(--muted); font-size: 11.5px; }
.steptable .dur { color: var(--muted); text-align: right; white-space: nowrap; }
.steptable .out { color: var(--muted); font-family: ui-monospace, monospace; font-size: 11.5px; }
.step .err, .steptable .err { color: var(--fail); font-size: 12px; }
.empty { color: var(--muted); padding: 56px; text-align: center; border: 1px dashed var(--border);
  border-radius: 12px; }
.bar { height: 8px; background: var(--border); border-radius: 4px; overflow: hidden; max-width: 240px; }
.bar > span { display: block; height: 100%; background: var(--fail); }
footer { color: var(--muted); padding: 20px 32px; border-top: 1px solid var(--border);
  font-size: 12px; display: flex; gap: 8px; align-items: center; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--pass); display: inline-block; }
.dot.live { animation: blink 1.4s ease-in-out infinite; }
@keyframes blink { 50% { opacity: .35; } }
"""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _badge(status: str) -> str:
    cls = status if status in ("passed", "failed", "running", "skipped") else "skipped"
    return f'<span class="badge {cls}">{_esc(status)}</span>'


def _dur(value: Any) -> str:
    return f"{value}s" if value is not None else "—"


def _ts(epoch: Any) -> str:
    if not epoch:
        return "—"
    try:
        return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError, OSError):
        return "—"


def _step_duration(step: dict) -> str:
    output = step.get("output")
    if isinstance(output, dict) and output.get("duration_s") is not None:
        return f"{output['duration_s']}s"
    started, finished = step.get("started_at"), step.get("finished_at")
    if started is not None and finished is not None and finished >= started:
        return f"{round(finished - started, 4)}s"
    return ""


def _step_hint(step: dict) -> str:
    """A compact, human-readable summary of a step's structured output."""
    output = step.get("output")
    if not isinstance(output, dict):
        return ""
    parts: list[str] = []
    if output.get("dry_run"):
        parts.append("dry-run")
    if output.get("exit") is not None:
        parts.append(f"exit={output['exit']}")
    if "status" in output:
        parts.append(f"status={output['status']}")
    if "checked" in output:
        parts.append(f"checked={output['checked']}")
    if output.get("failures"):
        parts.append(f"failures={len(output['failures'])}")
    return " · ".join(parts)


def _step_row(step: dict) -> str:
    attempts = step.get("attempts", 0)
    retried = f' <span style="color:var(--warn)">×{attempts}</span>' if attempts and attempts > 1 else ""
    dur = _step_duration(step)
    hint = _step_hint(step)
    err = f'<div class="err">{_esc(step["error"])}</div>' if step.get("error") else ""
    hint_html = f'<div class="out">{_esc(hint)}</div>' if hint else ""
    return (
        "<tr>"
        f'<td class="seq">{_esc(step.get("seq", ""))}</td>'
        f"<td>{_badge(step['status'])}</td>"
        f"<td><code>{_esc(step['action'])}</code>{retried}{err}{hint_html}</td>"
        f'<td class="ty">{_esc(step.get("type") or "")}</td>'
        f'<td class="dur">{_esc(dur)}</td>'
        "</tr>"
    )


def _integrity_badge(run: dict) -> str:
    integrity = run.get("integrity")
    if not integrity:
        return ""
    if integrity.get("ok"):
        title = f"Hash chain verified · head {integrity.get('head', '')[:16]}…"
        return f'<span class="badge verified" title="{_esc(title)}">&#10003; verified</span>'
    detail = integrity.get("reason", "chain broken")
    return f'<span class="badge tampered" title="{_esc(detail)}">&#9888; tampered</span>'


def _run_block(run: dict) -> str:
    steps = run.get("steps", [])
    steps_html = "".join(_step_row(s) for s in steps)
    steps_table = (
        f'<table class="steptable">{steps_html}</table>' if steps_html else "<em>no steps</em>"
    )
    goal = f'<span class="goal">{_esc(run["goal"])}</span>' if run.get("goal") else ""

    integrity = run.get("integrity") or {}
    head = integrity.get("head") or run.get("chain_head") or ""
    if integrity.get("ok"):
        chain = f'<span>sealed head <span class="chain">{_esc(head[:20])}…</span></span>'
    elif integrity:
        broken = integrity.get("broken_at")
        where = f" at step {broken}" if broken is not None else ""
        chain = (
            f'<span style="color:var(--fail)">&#9888; chain broken{_esc(where)} — '
            f'{_esc(integrity.get("reason", ""))}</span>'
        )
    else:
        chain = ""

    meta = (
        '<div class="runmeta">'
        f"<span>{len(steps)} step(s)</span>"
        f"<span>started <b>{_esc(_ts(run.get('started_at')))}</b></span>"
        f"<span>duration <b>{_dur(run.get('duration_s'))}</b></span>"
        f"{chain}"
        "</div>"
    )

    open_attr = "" if integrity.get("ok", True) else " open"
    cls = "" if integrity.get("ok", True) else ' class="tampered"'
    return (
        f"<details{cls}{open_attr}>"
        "<summary>"
        f"{_badge(run['status'])}"
        f"{_integrity_badge(run)}"
        f'<code class="mono">{_esc(run["id"])}</code>'
        f'<span class="rb">{_esc(run["runbook"])}</span>'
        f"{goal}"
        f'<span class="right">{_dur(run.get("duration_s"))}</span>'
        "</summary>"
        f"{meta}"
        f'<div class="steps">{steps_table}</div>'
        "</details>"
    )


def render_html(store: RunStore, title: str = "agentflow runs", limit: int = 200, live: bool = False) -> str:
    runs = store.list_runs(limit=limit)
    detailed = [store.get_run(r["id"]) or r for r in runs]
    stats = store.stats()
    by_status = stats.get("by_status", {})

    # Integrity rollup across all runs -- the hero metric of a governance console.
    verified = sum(1 for r in detailed if (r.get("integrity") or {}).get("ok"))
    tampered = sum(
        1 for r in detailed if r.get("integrity") and not r["integrity"].get("ok")
    )

    def _card(value: Any, label: str, cls: str = "", hint: str = "") -> str:
        hint_html = f'<div class="hint">{_esc(hint)}</div>' if hint else ""
        klass = f"card {cls}".strip()
        return (
            f'<div class="{klass}"><div class="n">{_esc(value)}</div>'
            f'<div class="l">{_esc(label)}</div>{hint_html}</div>'
        )

    status_class = {"passed": "ok", "failed": "bad", "running": "accent"}
    cards = _card(stats.get("total_runs", 0), "total runs")
    for status, count in sorted(by_status.items()):
        cards += _card(count, status, status_class.get(status, ""))
    if detailed:
        cards += _card(
            verified, "verified", "ok", hint="hash chain intact"
        )
        cards += _card(
            tampered,
            "tampered",
            "bad" if tampered else "",
            hint="audit trail altered" if tampered else "none detected",
        )

    if detailed:
        runs_html = "".join(_run_block(r) for r in detailed)
    else:
        runs_html = '<div class="empty">No runs recorded yet.<br>Execute a runbook to populate the ledger.</div>'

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
    admin_link = ""
    live_dot = ""
    if live:
        admin_link = '<a class="adminlink" href="/admin">Admin console &rarr;</a>'
        live_dot = '<span class="dot live"></span> live &middot; '
        refresh = (
            '<script>setInterval(()=>fetch("/api/runs").then(()=>location.reload()), 5000);</script>'
        )

    integrity_note = (
        f"{verified} verified"
        + (f" &middot; <span style=\"color:var(--fail)\">{tampered} tampered</span>" if tampered else "")
        if detailed
        else "no runs yet"
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title><style>{_CSS}</style>{refresh}</head>
<body>
<header>
  <div class="brand">
    <div class="logo">AF</div>
    <div>
      <h1>{_esc(title)}</h1>
      <div class="sub">Tamper-evident audit ledger for autonomous actions &middot; every step hash-chained &amp; verifiable</div>
    </div>
  </div>
  <div class="spacer"></div>
  {admin_link}
</header>
<main>
<div class="cards">{cards}</div>
<h2>Runs</h2>
{runs_html}
{flaky_html}
</main>
<footer><span class="dot"></span> {live_dot}Generated by agentflow &middot; {_esc(stats.get("total_runs", 0))} runs &middot; integrity: {integrity_note}</footer>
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
    from .auth import AuthConfig, headers_from_handler

    runbooks = runbooks or {}
    auth_cfg: AuthConfig | None = getattr(config, "_auth", None) if config else None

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

        def _require_auth(self) -> bool:
            if auth_cfg is None or not auth_cfg.enabled:
                return True
            ok, msg = auth_cfg.authorize(headers_from_handler(self))
            if not ok:
                self._send_json({"ok": False, "error": msg}, status=401)
            return ok

        def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            if path.startswith("/admin") or path.startswith("/api/admin"):
                if not self._require_auth():
                    return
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
            if not self._require_auth():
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
    auth=None,
):
    """Serve a live dashboard until interrupted. Returns the server (for tests)."""
    from http.server import HTTPServer
    from .auth import AuthConfig

    if config is not None and auth is not None:
        config._auth = auth  # type: ignore[attr-defined]
    elif config is not None:
        from .auth import auth_from_config

        config._auth = auth_from_config(config)  # type: ignore[attr-defined]

    handler = make_handler(
        store_path,
        title,
        runbooks=runbooks,
        resolve_runbook=resolve_runbook,
        config=config,
        admin_title=admin_title,
    )
    return HTTPServer((host, port), handler)
