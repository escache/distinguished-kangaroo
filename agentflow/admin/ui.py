"""Admin dashboard HTML — dynamic forms for every registered action."""

from __future__ import annotations

import html
import json

from .registry import action_catalog, domains


def render_admin_html(*, title: str = "agentflow admin") -> str:
    catalog = json.dumps(action_catalog())
    domain_list = json.dumps(domains())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root {{
  --bg:#0d1117; --panel:#161b22; --border:#30363d; --text:#e6edf3;
  --muted:#8b949e; --accent:#58a6ff; --pass:#2ea043; --fail:#f85149;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text);
  font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }}
header {{ padding:16px 24px; border-bottom:1px solid var(--border);
  display:flex; gap:16px; align-items:center; flex-wrap:wrap; }}
header h1 {{ margin:0; font-size:18px; }}
header a {{ color:var(--accent); text-decoration:none; }}
.layout {{ display:grid; grid-template-columns:260px 1fr 1fr; min-height:calc(100vh - 56px); }}
@media(max-width:1100px) {{ .layout {{ grid-template-columns:1fr; }} }}
aside {{ border-right:1px solid var(--border); padding:12px; overflow:auto; }}
main, .result {{ padding:16px; overflow:auto; }}
.result {{ border-left:1px solid var(--border); background:#0b0f14; }}
.domain {{ color:var(--muted); font-size:11px; text-transform:uppercase; margin:14px 0 6px; }}
.action-btn {{ display:block; width:100%; text-align:left; background:var(--panel);
  border:1px solid var(--border); color:var(--text); border-radius:8px;
  padding:8px 10px; margin-bottom:6px; cursor:pointer; }}
.action-btn:hover, .action-btn.active {{ border-color:var(--accent); }}
.action-btn small {{ display:block; color:var(--muted); font-size:11px; margin-top:2px; }}
label {{ display:block; margin:10px 0 4px; color:var(--muted); font-size:12px; }}
input, select, textarea {{ width:100%; background:#0b0f14; color:var(--text);
  border:1px solid var(--border); border-radius:6px; padding:8px; }}
textarea {{ min-height:72px; font-family:ui-monospace,monospace; }}
.run {{ background:var(--accent); color:#000; border:none; border-radius:8px;
  padding:10px 16px; font-weight:600; cursor:pointer; margin-top:12px; }}
.run:disabled {{ opacity:.5; cursor:not-allowed; }}
pre {{ white-space:pre-wrap; word-break:break-word; font-size:12px; margin:0; }}
.badge {{ display:inline-block; padding:2px 8px; border-radius:12px; font-size:11px; font-weight:600; }}
.ok {{ background:rgba(46,160,67,.2); color:var(--pass); }}
.bad {{ background:rgba(248,81,73,.2); color:var(--fail); }}
.filter {{ background:var(--panel); border:1px solid var(--border); color:var(--text);
  border-radius:6px; padding:6px 8px; }}
h2 {{ margin:0 0 8px; font-size:15px; }}
.desc {{ color:var(--muted); margin-bottom:12px; }}
</style></head>
<body>
<header>
  <h1>{html.escape(title)}</h1>
  <a href="/">Runs dashboard</a>
  <a href="/api/admin/actions" target="_blank">Actions API</a>
  <select id="domainFilter" class="filter" title="Filter domain"></select>
</header>
<div class="layout">
  <aside id="actionList"></aside>
  <main>
    <div id="empty">Select an action</div>
    <div id="formWrap" hidden>
      <h2 id="actionTitle"></h2>
      <div class="desc" id="actionDesc"></div>
      <form id="actionForm"></form>
      <button class="run" id="runBtn" type="button">Run action</button>
    </div>
  </main>
  <div class="result">
    <h2>Result</h2>
    <div id="status"></div>
    <pre id="output">(no runs yet)</pre>
  </div>
</div>
<script>
const CATALOG = {catalog};
const DOMAINS = {domain_list};
let current = null;

const domainFilter = document.getElementById('domainFilter');
domainFilter.innerHTML = '<option value="">All domains</option>' +
  DOMAINS.map(d => `<option value="${{d}}">${{d}}</option>`).join('');

function filtered() {{
  const d = domainFilter.value;
  return CATALOG.filter(a => !d || a.domain === d);
}}

function renderList() {{
  const list = document.getElementById('actionList');
  let html = '';
  let last = '';
  for (const a of filtered()) {{
    if (a.domain !== last) {{
      html += `<div class="domain">${{a.domain}}</div>`;
      last = a.domain;
    }}
    html += `<button type="button" class="action-btn" data-id="${{a.id}}">
      <strong>${{a.id}}</strong><small>${{a.description}}</small></button>`;
  }}
  list.innerHTML = html;
  list.querySelectorAll('.action-btn').forEach(btn => {{
    btn.onclick = () => selectAction(btn.dataset.id);
  }});
}}

function fieldFor(p) {{
  const id = 'p_' + p.name;
  if (p.type === 'boolean') {{
    return `<label><input type="checkbox" id="${{id}}" name="${{p.name}}"> ${{p.description || p.name}}</label>`;
  }}
  if (p.type === 'choice' && p.choices && p.choices.length) {{
    const opts = p.choices.map(c => `<option value="${{c}}">${{c || '(any)'}}</option>`).join('');
    return `<label for="${{id}}">${{p.description || p.name}}${{p.required?' *':''}}</label>
      <select id="${{id}}" name="${{p.name}}">${{opts}}</select>`;
  }}
  const type = p.type === 'integer' ? 'number' : (p.type === 'text' ? 'textarea' : 'text');
  const val = p.default != null ? ` value="${{p.default}}"` : '';
  if (type === 'textarea') {{
    return `<label for="${{id}}">${{p.description || p.name}}${{p.required?' *':''}}</label>
      <textarea id="${{id}}" name="${{p.name}}">${{p.default || ''}}</textarea>`;
  }}
  return `<label for="${{id}}">${{p.description || p.name}}${{p.required?' *':''}}</label>
    <input id="${{id}}" name="${{p.name}}"${{val}}>`;
}}

function selectAction(id) {{
  current = CATALOG.find(a => a.id === id);
  document.querySelectorAll('.action-btn').forEach(b => b.classList.toggle('active', b.dataset.id === id));
  document.getElementById('empty').hidden = true;
  document.getElementById('formWrap').hidden = false;
  document.getElementById('actionTitle').textContent = current.id;
  document.getElementById('actionDesc').textContent = current.description;
  document.getElementById('actionForm').innerHTML = current.params.map(fieldFor).join('');
}}

async function runAction() {{
  if (!current) return;
  const params = {{}};
  for (const p of current.params) {{
    const el = document.getElementById('p_' + p.name);
    if (!el) continue;
    if (p.type === 'boolean') params[p.name] = el.checked;
    else if (el.value !== '') params[p.name] = el.value;
  }}
  document.getElementById('runBtn').disabled = true;
  document.getElementById('status').innerHTML = '<span class="badge">running</span>';
  try {{
    const resp = await fetch('/api/admin/execute', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{action: current.id, params}}),
    }});
    const data = await resp.json();
    const ok = data.ok;
    document.getElementById('status').innerHTML =
      `<span class="badge ${{ok?'ok':'bad'}}">${{ok?'passed':'failed'}}</span> ` +
      `${{data.action}} · ${{data.duration_s}}s`;
    document.getElementById('output').textContent = JSON.stringify(data, null, 2);
  }} catch (e) {{
    document.getElementById('status').innerHTML = '<span class="badge bad">error</span>';
    document.getElementById('output').textContent = String(e);
  }} finally {{
    document.getElementById('runBtn').disabled = false;
  }}
}}

document.getElementById('runBtn').onclick = runAction;
domainFilter.onchange = renderList;
renderList();
if (CATALOG.length) selectAction(CATALOG[0].id);
</script>
</body></html>"""
