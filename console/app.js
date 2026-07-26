let tools = [];
let selected = null;

const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function loadTools() {
  tools = await (await fetch('/api/tools')).json();
  const list = $('#tool-list');
  const groups = {};
  tools.forEach((tool) => (groups[tool.group] ||= []).push(tool));
  list.innerHTML = Object.entries(groups).map(([group, entries]) =>
    `<h3>${escapeHtml(group)}</h3>${entries.map((tool) =>
      `<button class="tool-button" data-id="${escapeHtml(tool.id)}">${escapeHtml(tool.label)}</button>`).join('')}`
  ).join('');
  list.querySelectorAll('.tool-button').forEach((button) => button.onclick = () => selectTool(button.dataset.id));
  if (tools.length) selectTool(tools[0].id);
}

function selectTool(id) {
  selected = tools.find((tool) => tool.id === id);
  document.querySelectorAll('.tool-button').forEach((button) => button.classList.toggle('selected', button.dataset.id === id));
  const params = selected.params.map((param) => {
    const required = param.required ? ' required' : '';
    let input;
    if (param.type === 'bool') input = `<input type="checkbox" name="${escapeHtml(param.name)}" ${param.default ? 'checked' : ''}>`;
    else if (param.choices) input = `<select name="${escapeHtml(param.name)}"><option value="">(default)</option>${param.choices.map((v) =>
      `<option value="${escapeHtml(v)}" ${v === param.default ? 'selected' : ''}>${escapeHtml(v)}</option>`).join('')}</select>`;
    else input = `<input name="${escapeHtml(param.name)}" type="${param.type === 'int' ? 'number' : 'text'}" value="${param.default ?? ''}"${required}>`;
    return `<label>${escapeHtml(param.name)}${param.required ? ' *' : ''}${input}<small>${escapeHtml(param.help || '')}</small></label>`;
  }).join('');
  $('#tool-detail').innerHTML = `<h2>${escapeHtml(selected.label)}</h2><p>${escapeHtml(selected.description)}</p>
    <form id="run-form">${params}<button class="run" type="submit">Run</button></form>`;
  $('#run-form').onsubmit = runTool;
}

async function runTool(event) {
  event.preventDefault();
  const params = {};
  selected.params.forEach((param) => {
    const input = event.target.elements[param.name];
    if (!input) return;
    if (param.type === 'bool') params[param.name] = input.checked;
    else if (input.value !== '') params[param.name] = param.type === 'int' ? Number(input.value) : input.value;
  });
  $('#output').className = 'output';
  $('#output').textContent = 'Running…';
  try {
    const response = await fetch('/api/run', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({tool_id: selected.id, params})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Request failed');
    $('#output').innerHTML = `<div class="run-meta">returncode: <b>${result.returncode}</b> · duration: ${result.duration}s</div>
      <details open><summary>argv</summary><code>${escapeHtml(JSON.stringify(result.argv))}</code></details>
      <h3>stdout</h3><pre>${escapeHtml(result.stdout || '(empty)')}</pre>
      <h3>stderr</h3><pre>${escapeHtml(result.stderr || '(empty)')}</pre>`;
  } catch (error) { $('#output').textContent = `Error: ${error.message}`; }
}

async function loadArtifacts() {
  const response = await fetch('/api/artifacts');
  const artifacts = await response.json();
  $('#artifact-list').innerHTML = artifacts.map((artifact) =>
    `<button class="artifact-button" data-path="${escapeHtml(artifact.path)}">${escapeHtml(artifact.path)} <small>${artifact.size} B</small></button>`
  ).join('') || '<p>No output artifacts found.</p>';
  $('#artifact-list').querySelectorAll('.artifact-button').forEach((button) => button.onclick = () => showArtifact(button.dataset.path));
}

async function showArtifact(path) {
  const result = await (await fetch(`/api/artifact?path=${encodeURIComponent(path)}`)).json();
  $('#artifact-content').textContent = result.binary ? result.note : result.content;
}

document.querySelectorAll('.tab').forEach((tab) => tab.onclick = () => {
  document.querySelectorAll('.tab, .tab-panel').forEach((item) => item.classList.remove('active'));
  tab.classList.add('active'); $(`#${tab.dataset.tab}`).classList.add('active');
  if (tab.dataset.tab === 'artifacts') loadArtifacts();
});
loadTools();
