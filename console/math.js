let mathCatalog = null;
let mathPane = "atlas";
let mathDoc = null;

function mathBox(title, body, extra = "") {
  return `<article class="hunt math-card"><div class="top"><b>${escapeHtml(title)}</b>${extra}</div>${body}</article>`;
}

function formulaBlock(lines) {
  return `<pre class="formula">${lines.map(escapeHtml).join("\n")}</pre>`;
}

function flow(nodes) {
  return `<div class="flow">${nodes.map((node, i) =>
    `<div class="flow-node ${node.cls || ""}"><strong>${escapeHtml(node.t)}</strong><span>${escapeHtml(node.d || "")}</span></div>${i < nodes.length - 1 ? '<div class="flow-arrow">→</div>' : ""}`
  ).join("")}</div>`;
}

function stack(rows) {
  return `<div class="tower">${rows.map((row) =>
    `<div class="tower-row ${row.cls || ""}"><div class="tower-eq">${escapeHtml(row.eq)}</div><div class="tower-note">${escapeHtml(row.note || "")}</div></div>`
  ).join("")}</div>`;
}

function renderAtlas() {
  const ids = (mathCatalog.identities || []).map((item) =>
    mathBox(item.title, `${formulaBlock(item.tex)}<small>${escapeHtml(item.note)}</small>`, badge(item.id === "tower" ? "ok" : item.id === "budget" ? "warn" : "info"))
  ).join("");
  return `
    <div class="section-head"><h2>Relationship atlas</h2><p>How the pieces connect. C-Theory is a lossless rewrite of k, not a break of ECDLP.</p></div>
    <div class="math-grid">
      <div>
        <h2>Cubic tower</h2>
        ${stack([
          {eq: "k  = R₁³ + C₁·R₁² + D₁", note: "D₁ is the Phase-3 kangaroo unknown", cls: "accent"},
          {eq: "R₁ = R₂³ + C₂·R₂² + Δ₂", note: "Δ₂ is the Phase-2 remainder", cls: "accent"},
          {eq: "R₂ = S₃³ + γ₃·S₃² + δ₃", note: "S₃ is almost determined by N", cls: ""},
          {eq: "S₃ = S₄³ + γ₄·S₄² + δ₄", note: "S₄…S₈ collapse to 1 at high N", cls: ""},
          {eq: "S_L = ⌊2^((N−1)/3^L)⌋", note: "anchors: no key required", cls: "ok"},
        ])}
      </div>
      <div>
        <h2>Hunt pipeline</h2>
        ${flow([
          {t: "Phase 0", d: "S₃…S₈ from N", cls: "ok"},
          {t: "Phase 1", d: "FUSED R₂ window", cls: "info"},
          {t: "Phase 2", d: "feasible Δ₂ → R₁", cls: "info"},
          {t: "Phase 3", d: "D₁ kangaroo / slot", cls: "warn"},
        ])}
        <p class="muted" style="margin-top:12px">Collision, if a DP dump already contains one: <span class="formula-inline">d = k_tame + dist_tame − dist_wild</span></p>
      </div>
    </div>
    <div class="math-grid" style="margin-top:18px">
      <div>
        <h2>What is known vs hunted</h2>
        ${flow([
          {t: "Known from N", d: "S₃…S₈, γ₄, γ₅ at #135", cls: "ok"},
          {t: "Heuristic", d: "FUSED R₂, D₁/R₁² band", cls: "info"},
          {t: "Unknown", d: "D₁, and usually Δ₂", cls: "warn"},
        ])}
      </div>
      <div>
        <h2>Derivation chain</h2>
        ${flow([
          {t: "k", d: "private scalar", cls: "accent"},
          {t: "P = k·G", d: "compressed pubkey", cls: "info"},
          {t: "HASH160", d: "RIPEMD160(SHA256(P))", cls: ""},
          {t: "address", d: "P2PKH", cls: "ok"},
        ])}
      </div>
    </div>
    <div class="section-head" style="margin-top:22px"><h2>Identities</h2></div>
    ${ids}
    <p class="muted">Headline C-Theory speedup is retracted. The tower is still the right map of the search.</p>`;
}

function renderTowerPane() {
  return `
    <div class="section-head">
      <h2>Live tower</h2>
      <p>Anchors from N; full digits if the CSV has a private key.</p>
    </div>
    <form id="tower-form" class="math-toolbar">
      <label>Puzzle <input name="n" type="number" min="1" max="160" value="140"></label>
      <button class="run" type="submit">Compute</button>
    </form>
    <div id="tower-out" class="muted">Pick a puzzle and compute.</div>`;
}

function renderTowerResult(data) {
  const anchors = Object.entries(data.anchors || {}).map(([k, v]) =>
    `<div class="card"><div class="n">${v}</div><div class="l">${k}</div></div>`
  ).join("");
  let decomp = "";
  if (data.decomp) {
    const d = data.decomp;
    decomp = mathBox("Solved-key decomposition", `
      ${formulaBlock([
        `k  = ${d.R1}³ + ${d.C1}·${d.R1}² + ${d.D1}`,
        `R₁ = ${d.R2}³ + ${d.C2}·${d.R2}² + ${d.delta2}`,
        `R₂ = ${d.S3}³ + ${d.g3}·${d.S3}² + ${d.delta3}`,
        `S₃ = ${d.S4}³ + ${d.g4}·${d.S4}² + ${d.delta4}`,
        `S₄ = ${d.S5}³ + ${d.g5}·${d.S5}² + ${d.delta5}`,
      ])}
      <small>key prefix ${escapeHtml(data.key_prefix || "")}… · FUSED error ${data.fused_error_pct ?? "n/a"}%</small>`);
  } else {
    decomp = mathBox("No private key in CSV", `<p>Anchors and FUSED still apply. ${data.kangaroo ? "Kangaroo-eligible: D₁ kangaroo needs a slot (R₁, C₁)." : "Address-only: kangaroo cannot run."}</p>`);
  }
  return `
    <div class="cards">${anchors}
      <div class="card accent"><div class="n">${data.plain_kangaroo_bits}</div><div class="l">plain kangaroo bits</div></div>
      <div class="card ${data.solved ? "ok" : "warn"}"><div class="n">${data.fused_r2 ?? "—"}</div><div class="l">FUSED R₂</div></div>
    </div>
    ${decomp}
    <small class="muted">range 0x${escapeHtml(data.range_min)} … 0x${escapeHtml(data.range_max)} · ${escapeHtml(data.address)}</small>`;
}

function renderFigures() {
  const figs = (mathCatalog.figures || []).map((fig) => `
    <figure class="math-figure">
      <img src="${escapeHtml(fig.url)}" alt="${escapeHtml(fig.caption)}">
      <figcaption>${escapeHtml(fig.caption)}</figcaption>
    </figure>`).join("");
  return `<div class="section-head"><h2>Figures</h2><p>From <code>papers/figures/</code> (regenerate with <code>python3 scripts/plot_ctheory_figures.py</code>).</p></div>
    <div class="figure-grid">${figs}</div>`;
}

function renderPapers() {
  const groups = {};
  (mathCatalog.series || []).forEach((paper) => (groups[paper.group] ||= []).push(paper));
  const body = Object.entries(groups).map(([group, papers]) => `
    <h2>${escapeHtml(group)}</h2>
    <div class="paper-grid">${papers.map((paper) => {
      const pdfOk = paper.pdf_file && paper.pdf_file.exists;
      const texOk = paper.tex_file && paper.tex_file.exists;
      return `<button class="job-row" data-paper="${escapeHtml(paper.id)}">
        <div class="row"><b>${escapeHtml(paper.id)}. ${escapeHtml(paper.title)}</b>${badge(paper.tier)}</div>
        <small>${texOk ? "article" : pdfOk ? "PDF" : "missing"}</small>
      </button>`;
    }).join("")}</div>`).join("");
  const shor = mathCatalog.shor_pdf && mathCatalog.shor_pdf.exists
    ? `<p><button class="ghost" id="open-shor">Open shor-sim paper (main.pdf)</button></p>` : "";
  return `<div class="section-head"><h2>Research series (01–27)</h2><p>Rendered as articles. Math and evidence dumps are text; only real source stays in code blocks. PDF remains as an optional download.</p></div>
    ${shor}${body}<div id="paper-view"></div>`;
}

function renderLibrary() {
  const groups = {};
  (mathCatalog.library || []).forEach((doc) => (groups[doc.group] ||= []).push(doc));
  const nav = Object.entries(groups).map(([group, docs]) =>
    `<h3>${escapeHtml(group)}</h3>${docs.map((doc) =>
      `<button class="tool-button ${mathDoc && mathDoc.path === doc.path ? "selected" : ""}" data-root="${escapeHtml(doc.root)}" data-path="${escapeHtml(doc.path)}">${escapeHtml(doc.title)}</button>`
    ).join("")}`
  ).join("");
  return `<div class="layout math-lib">
    <aside>${nav}</aside>
    <div class="artifact-view"><div class="artifact-view-head"><code id="math-doc-path">Select a library document</code></div>
    <div id="math-doc" class="md-body muted">Cheat sheet, theorems, architecture mermaid, manuscript.</div></div>
  </div>`;
}

function renderMath() {
  const body = $("#math-body");
  if (!body || !mathCatalog) return;
  if (mathPane === "atlas") body.innerHTML = renderAtlas();
  else if (mathPane === "tower") {
    body.innerHTML = renderTowerPane();
    $("#tower-form").onsubmit = async (event) => {
      event.preventDefault();
      const n = Number(event.target.elements.n.value);
      $("#tower-out").textContent = "Computing…";
      try {
        const data = await api(`/api/math/tower?puzzle=${n}`);
        $("#tower-out").innerHTML = renderTowerResult(data);
      } catch (error) {
        $("#tower-out").textContent = error.message;
      }
    };
  } else if (mathPane === "figures") body.innerHTML = renderFigures();
  else if (mathPane === "papers") {
    body.innerHTML = renderPapers();
    $$("#math-body [data-paper]").forEach((button) => {
      button.onclick = () => openPaper(button.dataset.paper);
    });
    const shor = $("#open-shor");
    if (shor) shor.onclick = () => showPdf("papers", "main.pdf");
  } else if (mathPane === "library") {
    body.innerHTML = renderLibrary();
    $$("#math-body [data-path]").forEach((button) => {
      button.onclick = () => openLibrary(button.dataset.root, button.dataset.path, button);
    });
  }
}

function showPdf(root, path) {
  const host = $("#paper-view") || $("#math-doc");
  if (!host) return;
  const url = `/api/math/file?root=${encodeURIComponent(root)}&path=${encodeURIComponent(path)}`;
  host.innerHTML = `<iframe class="pdf-frame" src="${escapeHtml(url)}" title="${escapeHtml(path)}"></iframe>
    <p><a class="ghost" href="${escapeHtml(url)}" target="_blank" rel="noopener">Open in new tab</a></p>`;
}

async function openPaper(id) {
  const paper = mathCatalog.series.find((item) => item.id === id);
  if (!paper) return;
  const view = $("#paper-view");
  const pdfLink = paper.pdf_file && paper.pdf_file.exists
    ? `<p><a class="ghost" href="/api/math/file?root=papers&path=${encodeURIComponent(paper.pdf)}" target="_blank" rel="noopener">Original PDF</a></p>`
    : "";
  if (paper.tex_file && paper.tex_file.exists) {
    const payload = await api(`/api/math/file?root=papers&path=${encodeURIComponent(paper.tex)}`);
    view.innerHTML = `<div class="md-body article">${renderTex(payload.content)}${pdfLink}</div>`;
    if (window.mermaid) {
      try { await window.mermaid.run({ querySelector: "#paper-view .mermaid" }); } catch { /* keep source */ }
    }
    return;
  }
  if (paper.pdf_file && paper.pdf_file.exists) {
    showPdf("papers", paper.pdf);
    return;
  }
  view.textContent = "No PDF or TeX on disk for this paper.";
}

async function openLibrary(root, path, button) {
  mathDoc = {root, path};
  $$("#math-body [data-path]").forEach((el) => el.classList.toggle("selected", el.dataset.path === path));
  $("#math-doc-path").textContent = `${root}/${path}`;
  const payload = await api(`/api/math/file?root=${encodeURIComponent(root)}&path=${encodeURIComponent(path)}`);
  if (payload.binary) {
    $("#math-doc").textContent = payload.note || "binary";
    return;
  }
  $("#math-doc").className = "md-body";
  $("#math-doc").innerHTML = path.endsWith(".tex")
    ? renderTex(payload.content)
    : renderMarkdown(payload.content, root, path);
  if (window.mermaid) {
    try { await window.mermaid.run({ querySelector: "#math-doc .mermaid" }); } catch { /* keep source */ }
  }
}

function rewriteImage(src, root, path) {
  if (/^https?:/i.test(src)) return src;
  let rel = src.replace(/^\.\//, "");
  while (rel.startsWith("../")) rel = rel.slice(3);
  let useRoot = root;
  for (const name of ["papers", "docs", "wiki", "output"]) {
    if (rel.startsWith(name + "/")) {
      useRoot = name;
      rel = rel.slice(name.length + 1);
      break;
    }
  }
  if (!rel.includes("/") && path.includes("/")) {
    rel = `${path.split("/").slice(0, -1).join("/")}/${rel}`;
  }
  return `/api/math/file?root=${encodeURIComponent(useRoot)}&path=${encodeURIComponent(rel)}`;
}

const CODE_LANGS = new Set([
  "python", "py", "bash", "sh", "shell", "console", "zsh",
  "javascript", "js", "typescript", "ts", "rust", "rs",
  "c", "cpp", "h", "cu", "cuda", "json", "toml", "yaml", "yml",
  "html", "css", "sql", "diff", "xml", "rhai", "go", "java",
]);

function looksLikeSource(text) {
  const t = text.trim();
  if (!t) return false;
  if (/^(#!|import |from |def |class |function |const |let |var |fn |pub |package |using )/m.test(t)) return true;
  if (/^\s*(python3|pip |make |cd |git |cargo |nvcc |pytest )/m.test(t)) return true;
  if (/[{;]\s*$/m.test(t) && /[{}()]/.test(t) && /[=;]/.test(t)) return true;
  return false;
}

function looksLikeMath(text) {
  const t = text.trim();
  if (!t) return false;
  if (/^[A-Za-z₀-₉₁-₉SRkΔδγC]+\s*=/.test(t)) return true;
  return /[⌊⌋√≈∈·²³₁₂₃₄₅₆₇₈₉]|R₁|S₃|\\frac|\\lfloor/.test(t);
}

function looksLikeDiagram(text) {
  return /[│├└┌┐┘┬┴┼→←▼▲]|flowchart |-->/.test(text);
}

function classifyFence(info, code) {
  const raw = (info || "").trim();
  const lang = raw.split(/\s+/)[0].toLowerCase();
  if (lang === "mermaid") return {kind: "mermaid", caption: ""};
  if (/^\d+:\d+:/.test(raw)) return {kind: "code", caption: raw.replace(/^\d+:\d+:/, "")};
  if (CODE_LANGS.has(lang) || lang === "tex" || lang === "latex") return {kind: "code", caption: lang};
  if (lang === "math") return {kind: "formula", caption: ""};
  if (looksLikeSource(code)) return {kind: "code", caption: lang};
  if (looksLikeMath(code) && code.trim().split("\n").length <= 12) return {kind: "formula", caption: ""};
  if (looksLikeDiagram(code)) return {kind: "diagram", caption: ""};
  return {kind: "prose", caption: ""};
}

function renderFence(item) {
  const {kind, caption} = classifyFence(item.info, item.code);
  if (kind === "mermaid") return `<pre class="mermaid">${escapeHtml(item.code)}</pre>`;
  if (kind === "code") {
    const label = caption ? `<div class="code-label">${escapeHtml(caption)}</div>` : "";
    return `${label}<pre class="md-pre"><code>${escapeHtml(item.code)}</code></pre>`;
  }
  if (kind === "formula") return `<div class="formula">${escapeHtml(item.code.trim())}</div>`;
  if (kind === "diagram") return `<div class="ascii-diagram">${escapeHtml(item.code)}</div>`;
  return renderMarkdown(item.code, "", "");
}

function renderMarkdown(src, root, path) {
  const fences = [];
  let text = src.replace(/```([^\n]*)\n([\s\S]*?)```/g, (_, info, code) => {
    const i = fences.length;
    fences.push({info: info || "", code});
    return `\n\n%%FENCE${i}%%\n\n`;
  });
  const blocks = text.split(/\n{2,}/);
  const html = blocks.map((block) => {
    const fence = block.trim().match(/^%%FENCE(\d+)%%$/);
    if (fence) return renderFence(fences[Number(fence[1])]);
    const lines = block.split("\n");
    if (lines[0].startsWith("|") && lines.some((line) => /\|/.test(line))) {
      const rows = lines.filter((line) => !/^\s*\|?\s*:?-{3,}/.test(line.replace(/\|/g, "")));
      const cells = rows.map((row) => row.split("|").filter((c, i, a) => !(i === 0 && c.trim() === "") && !(i === a.length - 1 && c.trim() === "")));
      if (!cells.length) return "";
      const head = cells[0].map((c) => `<th>${inlineMd(c.trim(), root, path)}</th>`).join("");
      const body = cells.slice(1).map((row) => `<tr>${row.map((c) => `<td>${inlineMd(c.trim(), root, path)}</td>`).join("")}</tr>`).join("");
      return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
    }
    const h = block.match(/^(#{1,4})\s+(.*)$/);
    if (h) return `<h${h[1].length + 1}>${inlineMd(h[2], root, path)}</h${h[1].length + 1}>`;
    if (/^>\s?/.test(lines[0])) {
      return `<blockquote>${lines.map((line) => inlineMd(line.replace(/^>\s?/, ""), root, path)).join("<br>")}</blockquote>`;
    }
    if (/^[-*]\s/.test(lines[0])) {
      return `<ul>${lines.map((line) => `<li>${inlineMd(line.replace(/^[-*]\s+/, ""), root, path)}</li>`).join("")}</ul>`;
    }
    return `<p>${lines.map((line) => inlineMd(line, root, path)).join("<br>")}</p>`;
  }).join("");
  return html;
}

function inlineMd(text, root, path) {
  let out = escapeHtml(text);
  out = out.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_, alt, src) =>
    `<img alt="${escapeHtml(alt)}" src="${escapeHtml(rewriteImage(src, root, path))}">`);
  out = out.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, label, href) => {
    if (href.startsWith("http")) return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${label}</a>`;
    return label;
  });
  out = out.replace(/`([^`]+)`/g, (_, body) => {
    if (looksLikeSource(body) || /^(python3|pip |make )/.test(body)) {
      return `<code>${body}</code>`;
    }
    return `<span class="ident">${body}</span>`;
  });
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  return out;
}

function texMathToText(src) {
  return src
    .replace(/\\lfloor\s*/g, "⌊").replace(/\\rfloor\s*/g, "⌋")
    .replace(/\\ell/g, "ℓ").replace(/\\cdot/g, "·").replace(/\\times/g, "×")
    .replace(/\\approx/g, "≈").replace(/\\sim/g, "~").replace(/\\in\b/g, "∈")
    .replace(/\\geq/g, "≥").replace(/\\leq/g, "≤").replace(/\\neq/g, "≠")
    .replace(/\\infty/g, "∞").replace(/\\sqrt\{([^{}]*)\}/g, "√($1)")
    .replace(/\\frac\{([^{}]*)\}\{([^{}]*)\}/g, "($1)/($2)")
    .replace(/\\mathbf\{([^{}]*)\}/g, "$1").replace(/\\mathrm\{([^{}]*)\}/g, "$1")
    .replace(/\\text\{([^{}]*)\}/g, "$1").replace(/\\textbf\{([^{}]*)\}/g, "$1")
    .replace(/\\emph\{([^{}]*)\}/g, "$1")
    .replace(/\\left|\\right/g, "")
    .replace(/\\,/g, " ").replace(/\\;/g, " ").replace(/\\!/g, "")
    .replace(/\\_/g, "_").replace(/\\\{/g, "{").replace(/\\\}/g, "}")
    .replace(/\\#/g, "#").replace(/\\%/g, "%")
    .replace(/\$/g, "")
    .replace(/\s+/g, " ").trim();
}

function untexFlow(src) {
  let s = src;
  const math = [];
  s = s.replace(/\$\$([\s\S]*?)\$\$|\\\[([\s\S]*?)\\\]/g, (_, a, b) => {
    const i = math.length;
    math.push(`<div class="formula">${escapeHtml(texMathToText(a || b))}</div>`);
    return `\n\n%%MATH${i}%%\n\n`;
  });
  s = s.replace(/\$([^$]+)\$/g, (_, m) => {
    const i = math.length;
    math.push(`<span class="formula-inline">${escapeHtml(texMathToText(m))}</span>`);
    return `%%MATH${i}%%`;
  });
  s = s.replace(/\\(?:section|subsection|subsubsection)\*?\{([^{}]*)\}/g, (_, t) => `\n\n## ${t}\n\n`);
  s = s.replace(/\\begin\{abstract\}([\s\S]*?)\\end\{abstract\}/g, (_, t) => `\n\n> ${t.trim()}\n\n`);
  s = s.replace(/\\begin\{(?:itemize|enumerate)\}([\s\S]*?)\\end\{(?:itemize|enumerate)\}/g, (_, inner) =>
    inner.replace(/\\item\s*/g, "\n- "));
  s = s.replace(/\\begin\{quotation\}([\s\S]*?)\\end\{quotation\}/g, (_, t) => `\n\n> ${t.trim()}\n\n`);
  s = s.replace(/\\caption\{([^{}]*)\}/g, (_, t) => `\n\n*${t}*\n\n`);
  s = s.replace(/\\begin\{tabular\}(?:\[[^\]]*\])?\{[^}]*\}([\s\S]*?)\\end\{tabular\}/g, (_, rows) => {
    const lines = rows.replace(/\\toprule|\\midrule|\\bottomrule/g, "").trim().split(/\\\\\s*/);
    const table = lines.filter(Boolean).map((line) => "| " + line.split("&").map((c) => c.trim()).join(" | ") + " |").join("\n");
    return `\n\n${table}\n\n`;
  });
  s = s.replace(/\\begin\{(?:table|figure|algorithm|definition|empirical|theorem|proposition|corollary|remark|proof)\}(?:\[[^\]]*\])?(?:\[[^\]]*\])?/g, "");
  s = s.replace(/\\end\{(?:table|figure|algorithm|definition|empirical|theorem|proposition|corollary|remark|proof|document|center)\}/g, "");
  s = s.replace(/\\begin\{algorithmic\}(?:\[[^\]]*\])?([\s\S]*?)\\end\{algorithmic\}/g, (_, inner) => {
    const steps = inner
      .replace(/\\(State|Require|Ensure|For|EndFor|If|EndIf|Return|gets)\b/g, "\n$1")
      .replace(/\\[A-Za-z]+/g, " ")
      .replace(/[{}]/g, "");
    return `\n\n${steps.trim()}\n\n`;
  });
  s = s.replace(/\\(maketitle|noindent|centering|label\{[^}]*\}|cite\{[^}]*\}|ref\{[^}]*\})/g, "");
  s = s.replace(/\\textbf\{([^{}]*)\}/g, "**$1**");
  s = s.replace(/\\emph\{([^{}]*)\}/g, "*$1*");
  s = s.replace(/\\texttt\{([^{}]*)\}/g, "`$1`");
  s = s.replace(/\\authorblock|\\date\{\}|\\input\{[^}]*\}/g, "");
  s = s.replace(/\\[a-zA-Z]+(?:\[[^\]]*\])?(?:\{[^{}]*\})?/g, (m) => {
    const inner = m.match(/\{([^{}]*)\}$/);
    return inner ? inner[1] : "";
  });
  s = s.replace(/[{}]/g, "");
  s = s.replace(/~/g, " ").replace(/---/g, "—").replace(/--/g, "–");
  s = s.replace(/[ \t]+\n/g, "\n");
  return {text: s, math};
}

function renderTex(src) {
  let body = src.replace(/^[\s\S]*?\\begin\{document\}/, "");
  body = body.replace(/\\end\{document\}[\s\S]*$/, "");
  const listings = [];
  body = body.replace(/\\begin\{lstlisting\}(?:\[[^\]]*\])?\n?([\s\S]*?)\\end\{lstlisting\}/g, (_, code) => {
    const i = listings.length;
    listings.push(code.replace(/\\end\{lstlisting\}/, ""));
    return `\n\n%%LST${i}%%\n\n`;
  });
  body = body.replace(/\\begin\{verbatim\}\n?([\s\S]*?)\\end\{verbatim\}/g, (_, code) => {
    const i = listings.length;
    listings.push(code);
    return `\n\n%%LST${i}%%\n\n`;
  });
  const titleMatch = src.match(/\\title\{([\s\S]*?)\}/);
  const title = (titleMatch ? titleMatch[1] : "").replace(/\\textbf\{([^{}]*)\}/g, "$1").replace(/\\[a-z]+/g, " ").replace(/[{}]/g, " ").replace(/\s+/g, " ").trim();
  const flowed = untexFlow(body);
  let md = flowed.text;
  const listingHtml = listings.map((code) => {
    const kind = classifyFence("", code).kind;
    if (kind === "code") {
      return `<pre class="md-pre"><code>${escapeHtml(code)}</code></pre>`;
    }
    if (kind === "formula") return `<div class="formula">${escapeHtml(code.trim())}</div>`;
    if (kind === "diagram") return `<div class="ascii-diagram">${escapeHtml(code)}</div>`;
    return renderMarkdown(code, "papers", "series/dummy.md");
  });
  listingHtml.forEach((_, i) => {
    md = md.replace(`%%LST${i}%%`, `\n\n%%KEEP${i}%%\n\n`);
  });
  let html = (title ? `<h2>${escapeHtml(title)}</h2>` : "") + renderMarkdown(md, "papers", "series/dummy.md");
  listingHtml.forEach((block, i) => {
    html = html.replace(`<p>%%KEEP${i}%%</p>`, block).replace(`%%KEEP${i}%%`, block);
  });
  flowed.math.forEach((block, i) => {
    html = html.replace(`<p>%%MATH${i}%%</p>`, block).replace(`%%MATH${i}%%`, block);
  });
  return html;
}

async function loadMath() {
  if (!mathCatalog) mathCatalog = await api("/api/math/catalog");
  $$("#math-nav .chip").forEach((chip) => chip.classList.toggle("active", chip.dataset.pane === mathPane));
  renderMath();
}

function bindMathNav() {
  $$("#math-nav .chip").forEach((chip) => {
    chip.onclick = () => { mathPane = chip.dataset.pane; loadMath(); };
  });
  if (window.mermaid) {
    window.mermaid.initialize({ startOnLoad: false, theme: "dark", securityLevel: "strict" });
  }
}

bindMathNav();
