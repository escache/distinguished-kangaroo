/*
 * OSINT-US Workflow Dashboard — application logic
 * Vanilla JS, no build step, no network calls. State persists in
 * localStorage so an investigation survives a page reload.
 */
(function () {
  "use strict";

  const { ENTITY_TYPES, CATEGORIES, TOOLS, WORKFLOW_STEPS } = window.OSINT;
  const STORE_KEY = "osint-us-dashboard.v1";

  /* ------------------------------------------------------------------ state */
  const defaultState = () => ({
    targets: [], // { id, value, type, reviewed: {toolName:true}, notes }
    activeId: null,
    region: "all", // all | US
  });

  let state = load();

  function load() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) return Object.assign(defaultState(), JSON.parse(raw));
    } catch (_) {}
    return defaultState();
  }
  function save() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (_) {}
  }
  const activeTarget = () => state.targets.find((t) => t.id === state.activeId) || null;

  /* -------------------------------------------------- entity type detection */
  function detectType(value) {
    const v = (value || "").trim();
    if (!v) return "keyword";
    if (/^https?:\/\/\S+\.(?:png|jpe?g|gif|webp|bmp|svg)(?:\?\S*)?$/i.test(v)) return "image";
    if (/\S+@\S+\.\S+/.test(v)) return "email";
    if (/^(?:\d{1,3}\.){3}\d{1,3}$/.test(v)) return "ip";
    const digits = v.replace(/\D/g, "");
    if (/^[\d\s().+-]+$/.test(v) && digits.length >= 7 && digits.length <= 15) return "phone";
    if (/^https?:\/\//i.test(v)) return "image"; // generic URL -> treat as scannable/image url
    if (/^@?[a-z0-9._-]{2,30}$/i.test(v) && !v.includes(" ")) {
      // single token: domain vs username
      if (/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(v)) return "domain";
      return "username";
    }
    if (/^[a-z0-9.-]+\.[a-z]{2,}(?:\/\S*)?$/i.test(v)) return "domain";
    if (/^\d+\s+\S/.test(v) || /\b(st|street|ave|avenue|rd|road|blvd|dr|drive|ln|lane|ct|court)\b/i.test(v)) return "address";
    return "name"; // multi-word default
  }

  /* ----------------------------------------------------- token substitution */
  function tokens(target) {
    const v = (target.value || "").trim();
    const enc = encodeURIComponent(v);
    const words = v.split(/\s+/).filter(Boolean);
    const first = words[0] || "";
    const last = words.slice(1).join(" ") || words[0] || "";
    const digits = v.replace(/\D/g, "");
    const bareHost = v.replace(/^https?:\/\//i, "").replace(/\/.*$/, "").replace(/^www\./i, "");
    return {
      "{q}": enc,
      "{plus}": words.map(encodeURIComponent).join("+"),
      "{dash}": words.map((w) => w.toLowerCase().replace(/[^a-z0-9]+/g, "")).join("-"),
      "{first}": encodeURIComponent(first),
      "{last}": encodeURIComponent(last),
      "{phone}": digits,
      "{user}": encodeURIComponent(v.replace(/^@/, "")),
      "{domain}": encodeURIComponent(bareHost),
      "{ip}": enc,
      "{email}": enc,
      "{url}": enc,
    };
  }

  function buildUrl(template, target) {
    const map = tokens(target);
    return template.replace(/\{[a-z]+\}/g, (m) => (m in map ? map[m] : m));
  }

  /* Resolve which URL a tool should use for the given target. */
  function toolLinkFor(tool, target) {
    const t = target.type;
    if (tool.links && tool.links[t]) return buildUrl(tool.links[t], target);
    // graceful fallbacks so a tool can still be opened
    if (t !== "keyword" && tool.links && tool.links.keyword) return buildUrl(tool.links.keyword, target);
    return null;
  }

  function toolsFor(target) {
    return TOOLS.filter((tool) => {
      if (state.region === "US" && tool.region !== "US") return false;
      return !!toolLinkFor(tool, target);
    });
  }

  /* --------------------------------------------------------------- rendering */
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const el = (tag, attrs = {}, ...kids) => {
    const node = document.createElement(tag);
    for (const [k, val] of Object.entries(attrs)) {
      if (k === "class") node.className = val;
      else if (k === "html") node.innerHTML = val;
      else if (k.startsWith("on") && typeof val === "function") node.addEventListener(k.slice(2), val);
      else if (val !== null && val !== undefined) node.setAttribute(k, val);
    }
    for (const kid of kids) if (kid != null) node.append(kid.nodeType ? kid : document.createTextNode(kid));
    return node;
  };

  function renderTypeSelect() {
    const sel = $("#type-select");
    sel.innerHTML = "";
    sel.append(el("option", { value: "auto" }, "Auto-detect"));
    ENTITY_TYPES.forEach((t) => sel.append(el("option", { value: t.id }, `${t.icon} ${t.label}`)));
  }

  function renderTargets() {
    const wrap = $("#targets");
    wrap.innerHTML = "";
    if (!state.targets.length) {
      wrap.append(el("p", { class: "muted small" }, "No targets yet — add one above to start the workflow."));
      return;
    }
    state.targets.forEach((t) => {
      const meta = ENTITY_TYPES.find((e) => e.id === t.type);
      const total = toolsFor(t).length;
      const done = Object.values(t.reviewed || {}).filter(Boolean).length;
      const chip = el("div", { class: "chip" + (t.id === state.activeId ? " active" : ""),
          onclick: () => { state.activeId = t.id; save(); render(); } },
        el("span", { class: "chip-icon" }, meta ? meta.icon : "🔎"),
        el("span", { class: "chip-text" },
          el("strong", {}, t.value || "(empty)"),
          el("span", { class: "chip-sub" }, `${meta ? meta.label : t.type} · ${done}/${total} reviewed`)),
        el("button", { class: "chip-x", title: "Remove target", onclick: (ev) => { ev.stopPropagation(); removeTarget(t.id); } }, "×"));
      wrap.append(chip);
    });
  }

  function renderWorkflow() {
    const wrap = $("#workflow");
    wrap.innerHTML = "";
    WORKFLOW_STEPS.forEach((s) => {
      wrap.append(el("li", { class: "wf-step" },
        el("span", { class: "wf-num" }, String(s.id)),
        el("div", {}, el("strong", {}, s.title), el("p", { class: "muted small" }, s.text))));
    });
  }

  function renderTools() {
    const board = $("#board");
    board.innerHTML = "";
    const target = activeTarget();
    const summary = $("#active-summary");

    if (!target) {
      summary.textContent = "Add and select a target to generate one-click searches.";
      board.append(emptyState());
      return;
    }

    const available = toolsFor(target);
    const meta = ENTITY_TYPES.find((e) => e.id === target.type);
    summary.innerHTML = "";
    summary.append(
      el("span", { class: "pill" }, `${meta ? meta.icon + " " + meta.label : target.type}`),
      el("span", { class: "active-value" }, target.value || "(empty)"),
      el("span", { class: "muted small" }, `${available.length} tools available`));

    if (!target.value) {
      board.append(el("p", { class: "muted" }, "This target is empty. Edit it above to enable searches."));
      return;
    }

    CATEGORIES.forEach((cat) => {
      const items = available.filter((t) => t.cat === cat.id);
      if (!items.length) return;
      const reviewedCount = items.filter((t) => target.reviewed && target.reviewed[t.name]).length;

      const head = el("div", { class: "cat-head" },
        el("h3", {}, `${cat.icon} ${cat.label}`),
        el("span", { class: "muted small" }, `${reviewedCount}/${items.length}`),
        el("button", { class: "btn ghost small", onclick: () => launchAll(items, target) }, "Open all ↗"));

      const grid = el("div", { class: "grid" });
      items.forEach((tool) => grid.append(toolCard(tool, target)));
      board.append(el("section", { class: "cat" }, head, grid));
    });
  }

  function toolCard(tool, target) {
    const url = toolLinkFor(tool, target);
    const reviewed = !!(target.reviewed && target.reviewed[tool.name]);
    const card = el("div", { class: "card" + (reviewed ? " reviewed" : "") });
    const open = () => { window.open(url, "_blank", "noopener"); markReviewed(tool.name, true); };

    card.append(
      el("div", { class: "card-top" },
        el("a", { class: "card-title", href: url, target: "_blank", rel: "noopener",
            onclick: () => markReviewed(tool.name, true) }, tool.name),
        tool.region === "US" ? el("span", { class: "tag us" }, "US") : null),
      el("p", { class: "card-desc" }, tool.desc || ""),
      el("div", { class: "card-actions" },
        el("button", { class: "btn primary small", onclick: open }, "Search ↗"),
        el("a", { class: "btn ghost small", href: tool.home, target: "_blank", rel: "noopener" }, "Home"),
        el("label", { class: "check" },
          el("input", { type: "checkbox", ...(reviewed ? { checked: "checked" } : {}),
            onchange: (e) => markReviewed(tool.name, e.target.checked) }),
          el("span", {}, "Reviewed"))));
    return card;
  }

  function emptyState() {
    return el("div", { class: "empty" },
      el("div", { class: "empty-icon" }, "🕵️"),
      el("h2", {}, "Start an investigation"),
      el("p", { class: "muted" }, "Enter a name, username, email, phone, domain, IP or address above. The dashboard auto-detects the type and assembles deep-link searches across every relevant OSINT tool."));
  }

  function renderNotes() {
    const ta = $("#notes");
    const target = activeTarget();
    ta.value = target ? (target.notes || "") : "";
    ta.disabled = !target;
  }

  function render() {
    renderTargets();
    renderTools();
    renderNotes();
    $("#region-toggle").textContent = state.region === "US" ? "Region: US only" : "Region: All";
  }

  /* ---------------------------------------------------------------- actions */
  function addTarget(value, typeChoice) {
    value = (value || "").trim();
    if (!value) return;
    const type = !typeChoice || typeChoice === "auto" ? detectType(value) : typeChoice;
    const id = "t" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
    const target = { id, value, type, reviewed: {}, notes: "" };
    state.targets.push(target);
    state.activeId = id;
    save();
    render();
  }
  function removeTarget(id) {
    state.targets = state.targets.filter((t) => t.id !== id);
    if (state.activeId === id) state.activeId = state.targets.length ? state.targets[0].id : null;
    save();
    render();
  }
  function markReviewed(toolName, val) {
    const target = activeTarget();
    if (!target) return;
    target.reviewed = target.reviewed || {};
    target.reviewed[toolName] = !!val;
    save();
    renderTargets();
    renderTools();
  }
  function launchAll(items, target) {
    if (items.length > 4 && !confirm(`Open ${items.length} tabs? Your browser may block pop-ups — allow them for this site.`)) return;
    items.forEach((tool) => {
      const url = toolLinkFor(tool, target);
      if (url) { window.open(url, "_blank", "noopener"); markReviewed(tool.name, true); }
    });
  }

  /* ------------------------------------------------------------ export report */
  function buildReport() {
    const lines = ["# OSINT investigation report", "", `Generated: ${new Date().toISOString()}`, ""];
    if (!state.targets.length) lines.push("_No targets recorded._");
    state.targets.forEach((t) => {
      const meta = ENTITY_TYPES.find((e) => e.id === t.type);
      lines.push(`## ${t.value}  _(${meta ? meta.label : t.type})_`, "");
      const items = toolsFor(t);
      items.forEach((tool) => {
        const done = t.reviewed && t.reviewed[tool.name] ? "x" : " ";
        const url = toolLinkFor(tool, t);
        lines.push(`- [${done}] **${tool.name}** — ${url}`);
      });
      if (t.notes && t.notes.trim()) lines.push("", "**Notes:**", "", t.notes.trim());
      lines.push("");
    });
    return lines.join("\n");
  }
  function exportReport() {
    const blob = new Blob([buildReport()], { type: "text/markdown" });
    const a = el("a", { href: URL.createObjectURL(blob), download: `osint-report-${Date.now()}.md` });
    document.body.append(a); a.click(); a.remove();
  }
  function copyReport() {
    navigator.clipboard?.writeText(buildReport()).then(
      () => toast("Report copied to clipboard"),
      () => toast("Copy failed — use Export instead"));
  }

  function toast(msg) {
    const t = el("div", { class: "toast" }, msg);
    document.body.append(t);
    requestAnimationFrame(() => t.classList.add("show"));
    setTimeout(() => { t.classList.remove("show"); setTimeout(() => t.remove(), 300); }, 1800);
  }

  /* -------------------------------------------------------------------- init */
  function bind() {
    const form = $("#search-form");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const input = $("#target-input");
      addTarget(input.value, $("#type-select").value);
      input.value = "";
      input.focus();
    });

    // live type hint
    $("#target-input").addEventListener("input", (e) => {
      const sel = $("#type-select");
      if (sel.value !== "auto") return;
      const t = detectType(e.target.value);
      const meta = ENTITY_TYPES.find((m) => m.id === t);
      $("#detect-hint").textContent = e.target.value.trim() ? `→ ${meta.icon} ${meta.label}` : "";
    });

    $("#region-toggle").addEventListener("click", () => {
      state.region = state.region === "US" ? "all" : "US";
      save(); render();
    });
    $("#notes").addEventListener("input", (e) => {
      const target = activeTarget();
      if (target) { target.notes = e.target.value; save(); }
    });
    $("#export-btn").addEventListener("click", exportReport);
    $("#copy-btn").addEventListener("click", copyReport);
    $("#clear-btn").addEventListener("click", () => {
      if (confirm("Clear the entire case (all targets & notes)?")) { state = defaultState(); save(); render(); }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderTypeSelect();
    renderWorkflow();
    bind();
    render();
  });
})();
