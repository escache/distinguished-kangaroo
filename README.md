# OSINT-US Workflow Dashboard

A lightweight, **workflow-driven** OSINT dashboard inspired by the public
[OSINT-US start.me board](https://start.me/p/GEQXv7/osint-us).

Instead of being a flat list of links, this dashboard **integrates the tools
into a workflow**: you enter a target **once** (a name, username, email, phone,
domain, IP or address), and it instantly assembles **one-click deep-link
searches** into every relevant tool — grouped by investigation stage — while
tracking your progress and letting you export a report.

> ⚖️ **For lawful, ethical OSINT only.** Use it to investigate information you
> are legally permitted to access. Respect each site's Terms of Service,
> platform rules and applicable privacy law.

## Why it's a "workflow", not a link list

| start.me board | This dashboard |
| --- | --- |
| You click a tool, then re-type your query into each site | Type the target **once** → every tool is pre-filled |
| Flat categories | Guided 7-step investigation workflow |
| No state | Per-target progress tracking, notes & report export |
| Manual cross-referencing | "Open all" launches a whole category at once |

## Features

- **Auto-detect entity type** — paste a value and it figures out whether it's a
  name, email, phone, username, domain, IP, address or image URL (override it
  with the dropdown).
- **Deep-link search generation** — each tool exposes URL templates per entity
  type, so a single click opens a pre-filled search.
- **Multiple targets / pivots** — add as many targets as your case needs and
  switch between them; each keeps its own progress and notes.
- **Progress tracking** — mark tools "reviewed"; chips show `done/total`.
- **Region filter** — narrow to US-specific tools.
- **Notes + report export** — export a Markdown report (with checkboxes, links
  and notes) or copy it to the clipboard.
- **100% local & offline** — no backend, no tracking. State is saved in your
  browser's `localStorage`; nothing is sent anywhere.

## Tool categories

Search engines · People search (US) · Telephone · Email · Usernames ·
SOCMINT/social · Business records · Domain/IP/web · Images & faces · Maps & geo.

## Run it

It's a static site — no build step or dependencies.

```bash
# Option 1: just open the file
open index.html            # macOS  (use xdg-open on Linux)

# Option 2: serve it (recommended so pop-up/new-tab behaviour is consistent)
python3 -m http.server 8080
# then visit http://localhost:8080
```

> Tip: the **"Open all ↗"** buttons open several tabs at once. Allow pop-ups for
> the site the first time your browser blocks them.

## Project structure

```
index.html              # app shell
assets/css/styles.css   # dark dashboard theme
assets/js/tools.js      # tool catalogue + URL templates + workflow steps
assets/js/app.js        # detection engine, rendering, case state, export
```

## Extending the tool catalogue

Add an entry to `TOOLS` in `assets/js/tools.js`. Each tool maps an entity type
to a URL template; supported tokens are documented at the top of that file
(e.g. `{q}`, `{plus}`, `{dash}`, `{first}`, `{last}`, `{phone}`, `{user}`,
`{domain}`, `{ip}`, `{email}`, `{url}`).

```js
{
  name: "Example", cat: "people", region: "US", home: "https://example.com",
  desc: "What it does.",
  links: { name: "https://example.com/search?q={plus}", phone: "https://example.com/{phone}" }
}
```
