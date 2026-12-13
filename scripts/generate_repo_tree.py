#!/usr/bin/env python3
"""Generate PR-friendly split repository trees for Distinguished Kangaroo.

Why split?
  A single 10k+ line tree conflicts on every PR. One shard per top-level
  directory (plus one shard for root files) means a PR usually touches
  only the shard(s) for paths it changed.

Default exclusions keep staging / VCS / caches out of committed docs:
  .git, __pycache__, .venv, research-archive, research-results, organization

Usage:
  python3 scripts/generate_repo_tree.py
  python3 scripts/generate_repo_tree.py --only kangaroo_solver,research
  python3 scripts/generate_repo_tree.py --changed-from master
  python3 scripts/generate_repo_tree.py --include-staging   # local-only full dump
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "repo-tree"
SHARDS = OUT / "shards"

DEFAULT_EXCLUDE_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "research-archive",
    "research-results",
    "organization",
}

# Do not nest generated tree docs inside shards (avoids self-churn / PR noise).
SKIP_RELATIVE_PREFIXES = (
    "docs/repo-tree",
)

ROOT_FILES_SHARD = "_root-files"


@dataclass
class Counts:
    dirs: int = 0
    files: int = 0
    links: int = 0

    def add(self, other: "Counts") -> None:
        self.dirs += other.dirs
        self.files += other.files
        self.links += other.links


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def should_skip_dir(name: str, include_staging: bool) -> bool:
    if name in DEFAULT_EXCLUDE_DIRS:
        if include_staging and name in {"research-archive", "research-results", "organization"}:
            return False
        return True
    return False


def is_skipped_relative(path: Path) -> bool:
    try:
        rel = path.relative_to(ROOT).as_posix()
    except ValueError:
        return False
    return any(rel == pref or rel.startswith(pref + "/") for pref in SKIP_RELATIVE_PREFIXES)


def list_entries(path: Path, include_staging: bool) -> list[Path]:
    try:
        entries = list(path.iterdir())
    except PermissionError:
        return []
    out = []
    for e in entries:
        if e.name == ".git" and path == ROOT:
            continue
        if e.is_dir() and not e.is_symlink() and should_skip_dir(e.name, include_staging):
            continue
        if e.name in {"__pycache__"}:
            continue
        if is_skipped_relative(e):
            continue
        out.append(e)
    return sorted(out, key=lambda p: (not p.is_dir() or p.is_symlink(), p.name.lower()))


def render_tree(dir_path: Path, include_staging: bool, prefix: str = "") -> tuple[list[str], Counts]:
    lines: list[str] = []
    counts = Counts()
    entries = list_entries(dir_path, include_staging)
    for i, entry in enumerate(entries):
        last = i == len(entries) - 1
        branch = "└── " if last else "├── "
        extension = "    " if last else "│   "
        if entry.is_symlink():
            counts.links += 1
            try:
                target = entry.readlink()
            except OSError:
                target = "?"
            lines.append(f"{prefix}{branch}{entry.name} -> {target}")
        elif entry.is_dir():
            counts.dirs += 1
            lines.append(f"{prefix}{branch}{entry.name}/")
            sub_lines, sub_counts = render_tree(entry, include_staging, prefix + extension)
            lines.extend(sub_lines)
            counts.add(sub_counts)
        else:
            counts.files += 1
            lines.append(f"{prefix}{branch}{entry.name}")
    return lines, counts


def shard_name_for_top(entry: Path) -> str:
    if entry.is_dir() and not entry.is_symlink():
        return entry.name
    return ROOT_FILES_SHARD


def write_shard(name: str, header: list[str], body: list[str], counts: Counts) -> dict:
    SHARDS.mkdir(parents=True, exist_ok=True)
    safe = name.replace("/", "_")
    txt = SHARDS / f"{safe}.tree.txt"
    content = "\n".join(header + body) + "\n"
    txt.write_text(content)
    meta = {
        "name": name,
        "file": f"shards/{safe}.tree.txt",
        "dirs": counts.dirs,
        "files": counts.files,
        "links": counts.links,
        "lines": len(header) + len(body),
        "bytes": len(content.encode()),
    }
    (SHARDS / f"{safe}.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def generate(include_staging: bool, only: set[str] | None) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    SHARDS.mkdir(parents=True, exist_ok=True)

    top = list_entries(ROOT, include_staging)
    # Group root files into one shard; each top-level dir is its own shard
    root_files: list[Path] = []
    top_dirs: list[Path] = []
    for e in top:
        if e.is_dir() and not e.is_symlink():
            top_dirs.append(e)
        else:
            root_files.append(e)

    metas: list[dict] = []
    total = Counts()

    # Root files shard
    if only is None or ROOT_FILES_SHARD in only:
        body: list[str] = []
        counts = Counts()
        for i, entry in enumerate(sorted(root_files, key=lambda p: p.name.lower())):
            last = i == len(root_files) - 1
            branch = "└── " if last else "├── "
            if entry.is_symlink():
                counts.links += 1
                try:
                    target = entry.readlink()
                except OSError:
                    target = "?"
                body.append(f"{branch}{entry.name} -> {target}")
            else:
                counts.files += 1
                body.append(f"{branch}{entry.name}")
        header = [
            f"Shard: {ROOT_FILES_SHARD}",
            f"Root: {ROOT}",
            f"Generated: {now_iso()}",
            f"Counts: dirs={counts.dirs} files={counts.files} links={counts.links}",
            "",
            f"{ROOT_FILES_SHARD}/",
        ]
        meta = write_shard(ROOT_FILES_SHARD, header, body, counts)
        metas.append(meta)
        total.add(counts)

    for d in top_dirs:
        if only is not None and d.name not in only:
            continue
        body, counts = render_tree(d, include_staging)
        header = [
            f"Shard: {d.name}",
            f"Root: {ROOT / d.name}",
            f"Generated: {now_iso()}",
            f"Counts: dirs={counts.dirs} files={counts.files} links={counts.links}",
            "",
            f"{d.name}/",
        ]
        meta = write_shard(d.name, header, body, counts)
        metas.append(meta)
        total.add(counts)

    metas.sort(key=lambda m: m["name"].lower())
    manifest = {
        "generated_at": now_iso(),
        "root": str(ROOT),
        "include_staging": include_staging,
        "exclude_dirs": sorted(DEFAULT_EXCLUDE_DIRS),
        "shard_count": len(metas),
        "totals": {"dirs": total.dirs, "files": total.files, "links": total.links},
        "shards": metas,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (OUT / "manifest.js").write_text(
        "window.DK_REPO_TREE_MANIFEST = " + json.dumps(manifest, indent=2) + ";\n"
    )

    # INDEX.md — stable structure, only counts/dates churn a little
    index_lines = [
        "# Repository tree (split shards)",
        "",
        "Generated trees are split so pull requests usually touch only the shard(s)",
        "matching paths they change. Regenerate with:",
        "",
        "```bash",
        "make repo-tree",
        "# or only shards affected by this branch:",
        "python3 scripts/generate_repo_tree.py --changed-from master",
        "```",
        "",
        f"Generated: `{manifest['generated_at']}`",
        "",
        f"Totals (committed view): **{total.dirs}** dirs, **{total.files}** files, **{total.links}** symlinks across **{len(metas)}** shards.",
        "",
        "Excluded from committed shards: "
        + ", ".join(f"`{x}`" for x in sorted(DEFAULT_EXCLUDE_DIRS))
        + ".",
        "",
        "Open `viewer.html` in a browser for search across shards.",
        "",
        "## Shards",
        "",
        "| Shard | Files | Dirs | Links | Lines |",
        "|---|---:|---:|---:|---:|",
    ]
    for m in metas:
        index_lines.append(
            f"| [`{m['name']}`]({m['file']}) | {m['files']} | {m['dirs']} | {m['links']} | {m['lines']} |"
        )
    index_lines.append("")
    (OUT / "INDEX.md").write_text("\n".join(index_lines))

    # Remove stale shards not in this generation when doing a full generate
    if only is None:
        keep = {Path(m["file"]).name for m in metas}
        keep |= {Path(m["file"]).name.replace(".tree.txt", ".meta.json") for m in metas}
        for p in SHARDS.glob("*"):
            if p.name not in keep:
                p.unlink()

    return manifest


def resolve_base_ref(base_ref: str) -> str:
    candidates = [base_ref, "origin/master", "origin/main", "master", "main"]
    seen = []
    for ref in candidates:
        if ref in seen:
            continue
        seen.append(ref)
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--verify", ref],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return ref
    raise SystemExit(f"Could not resolve base ref from: {', '.join(seen)}")


def changed_top_level_shards(base_ref: str) -> set[str]:
    """Return shard names affected by files changed vs base_ref."""
    base_ref = resolve_base_ref(base_ref)
    try:
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "diff", "--name-only", f"{base_ref}...HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as e:
        print(e.stderr, file=sys.stderr)
        raise SystemExit(2) from e
    shards: set[str] = set()
    for line in proc.stdout.splitlines():
        path = line.strip()
        if not path:
            continue
        # ignore generated tree docs themselves to avoid loops
        if path.startswith("docs/repo-tree/"):
            continue
        top = path.split("/", 1)[0]
        top_path = ROOT / top
        if top_path.is_dir() and not top_path.is_symlink():
            if top in DEFAULT_EXCLUDE_DIRS:
                continue
            shards.add(top)
        else:
            shards.add(ROOT_FILES_SHARD)
    return shards


def write_viewer() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    SHARDS.mkdir(parents=True, exist_ok=True)
    viewer = OUT / "viewer.html"
    viewer.write_text(
        """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>DK repo tree (sharded)</title>
<style>
  :root {
    --bg:#0f1419; --panel:#1a2332; --text:#e7ecf3; --muted:#8b9bb4;
    --dir:#6cb6ff; --file:#d6deeb; --link:#c3a6ff; --accent:#3ddc97; --border:#243247;
  }
  * { box-sizing: border-box; }
  body { margin:0; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; background:var(--bg); color:var(--text); }
  header { position:sticky; top:0; z-index:2; background:#152033f2; padding:1rem 1.25rem; border-bottom:1px solid var(--border); }
  h1 { margin:0 0 .35rem; font-size:1.1rem; }
  .sub { color:var(--muted); font-size:.82rem; }
  .controls { display:flex; gap:.75rem; flex-wrap:wrap; align-items:center; margin-top:.85rem; }
  input[type=search], select {
    background:var(--panel); color:var(--text); border:1px solid #314560; border-radius:8px;
    padding:.55rem .75rem; font:inherit;
  }
  input[type=search] { flex:1; min-width:220px; }
  main { display:grid; grid-template-columns: 240px 1fr; gap:0; min-height: calc(100vh - 110px); }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
  #sidebar { border-right:1px solid var(--border); background:#121a26; overflow:auto; padding:.75rem; }
  #sidebar button {
    display:block; width:100%; text-align:left; background:transparent; color:var(--text);
    border:0; border-radius:6px; padding:.4rem .55rem; font:inherit; cursor:pointer;
  }
  #sidebar button:hover, #sidebar button.active { background:#243247; }
  #sidebar .count { color:var(--muted); font-size:.75rem; }
  #view { padding:1rem 1.25rem 2rem; overflow:auto; }
  #tree {
    background:var(--panel); border:1px solid var(--border); border-radius:12px;
    padding:1rem; white-space:pre; line-height:1.35; font-size:12.5px;
  }
  .dir { color:var(--dir); } .file { color:var(--file); } .link { color:var(--link); } .meta { color:var(--muted); }
  .hit { background:#3ddc9733; outline:1px solid #3ddc97aa; }
  .hidden { display:none; }
  .stat { color:var(--muted); font-size:.8rem; }
</style>
</head>
<body>
<header>
  <h1>Distinguished Kangaroo — sharded repo tree</h1>
  <div class="sub" id="subtitle">Loading manifest…</div>
  <div class="controls">
    <select id="shardSelect"><option value="">All shards (search)</option></select>
    <input id="q" type="search" placeholder="Filter paths…" autocomplete="off"/>
    <span class="stat" id="stats"></span>
  </div>
</header>
<main>
  <aside id="sidebar"></aside>
  <section id="view"><div id="tree"></div></section>
</main>
<script src="manifest.js"></script>
<script>
const manifest = window.DK_REPO_TREE_MANIFEST;
const subtitle = document.getElementById('subtitle');
const sidebar = document.getElementById('sidebar');
const tree = document.getElementById('tree');
const q = document.getElementById('q');
const stats = document.getElementById('stats');
const shardSelect = document.getElementById('shardSelect');
const cache = new Map();
let currentShard = null;

subtitle.textContent = `Generated ${manifest.generated_at} · ${manifest.shard_count} shards · ${manifest.totals.files} files`;

function classify(line) {
  if (!line.startsWith('├') && !line.startsWith('└') && !line.startsWith('│')) return 'meta';
  if (line.includes(' -> ')) return 'link';
  if (line.trimEnd().endsWith('/')) return 'dir';
  return 'file';
}

function renderText(text) {
  const lines = text.split(/\\r?\\n/);
  tree.innerHTML = lines.map(line => {
    const cls = classify(line);
    const esc = line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    return `<div class="${cls}">${esc}</div>`;
  }).join('');
  applyFilter();
}

async function loadShard(name) {
  currentShard = name;
  [...sidebar.querySelectorAll('button')].forEach(b => b.classList.toggle('active', b.dataset.name === name));
  shardSelect.value = name || '';
  if (!name) {
    tree.innerHTML = '<div class="meta">Select a shard, or type a filter to search across shards.</div>';
    applyFilter();
    return;
  }
  const meta = manifest.shards.find(s => s.name === name);
  if (!meta) return;
  if (!cache.has(name)) {
    const res = await fetch(meta.file);
    cache.set(name, await res.text());
  }
  renderText(cache.get(name));
}

async function searchAll(term) {
  const hits = [];
  for (const s of manifest.shards) {
    if (!cache.has(s.name)) {
      const res = await fetch(s.file);
      cache.set(s.name, await res.text());
    }
    const text = cache.get(s.name);
    for (const line of text.split(/\\r?\\n/)) {
      if (line.toLowerCase().includes(term)) hits.push({shard: s.name, line});
    }
  }
  tree.innerHTML = hits.length
    ? hits.slice(0, 5000).map(h => {
        const esc = h.line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
        return `<div class="hit"><span class="meta">[${h.shard}]</span> ${esc}</div>`;
      }).join('') + (hits.length > 5000 ? `<div class="meta">… ${hits.length-5000} more</div>` : '')
    : '<div class="meta">No matches.</div>';
  stats.textContent = `${hits.length} match(es) across shards`;
}

function applyFilter() {
  const term = q.value.trim().toLowerCase();
  if (!currentShard) {
    if (term) searchAll(term);
    else {
      tree.innerHTML = '<div class="meta">Select a shard from the sidebar, or search across all shards.</div>';
      stats.textContent = `${manifest.shard_count} shards`;
    }
    return;
  }
  const nodes = [...tree.querySelectorAll('div')];
  let shown = 0;
  for (const n of nodes) {
    n.classList.remove('hit');
    if (!term) { n.classList.remove('hidden'); shown++; continue; }
    const ok = n.textContent.toLowerCase().includes(term);
    n.classList.toggle('hidden', !ok);
    if (ok) { shown++; n.classList.add('hit'); }
  }
  stats.textContent = term ? `${shown} match(es)` : `${nodes.length} lines`;
}

// sidebar + select
for (const s of manifest.shards) {
  const btn = document.createElement('button');
  btn.dataset.name = s.name;
  btn.innerHTML = `${s.name}<div class="count">${s.files} files · ${s.lines} lines</div>`;
  btn.onclick = () => loadShard(s.name);
  sidebar.appendChild(btn);
  const opt = document.createElement('option');
  opt.value = s.name; opt.textContent = s.name;
  shardSelect.appendChild(opt);
}
shardSelect.onchange = () => loadShard(shardSelect.value || null);
q.addEventListener('input', () => {
  if (!currentShard && q.value.trim()) searchAll(q.value.trim().toLowerCase());
  else applyFilter();
});
loadShard(null);
</script>
</body>
</html>
"""
    )


def write_readme() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "README.md").write_text(
        """# Repo tree docs (PR-friendly)

## Problem

One giant `DK-FULL-TREE.txt` changes on almost every commit and creates merge conflicts.

## Layout

| Path | Role |
|---|---|
| `shards/<name>.tree.txt` | Tree for one top-level directory (or `_root-files`) |
| `shards/<name>.meta.json` | Counts for that shard |
| `manifest.json` / `manifest.js` | Shard index for the HTML viewer |
| `viewer.html` | Browse / search shards in a browser |
| `INDEX.md` | Human index table |

## Update workflow (avoids conflicts)

```bash
# Full regenerate (local or CI on main)
make repo-tree

# On a feature branch: only rewrite shards touched by your changes
python3 scripts/generate_repo_tree.py --changed-from master
```

Generated shard files use a `merge=ours` strategy in `.gitattributes`.
If two PRs still touch the same shard, keep one side and regenerate:

```bash
make repo-tree
git add docs/repo-tree
```

## Staging trees (local only)

`research-archive/`, `research-results/`, and `organization/` stay out of committed shards.
For a local full dump including staging:

```bash
python3 scripts/generate_repo_tree.py --include-staging --out-staging
```

## View

```bash
make repo-tree-open
# or open docs/repo-tree/viewer.html
```
"""
    )


def write_staging_full(out_dir: Path) -> None:
    """Write a local-only monolithic tree including staging dirs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    body, counts = render_tree(ROOT, include_staging=True)
    header = [
        "Distinguished Kangaroo full directory tree (includes staging)",
        f"Root: {ROOT}",
        f"Generated: {now_iso()}",
        f"Counts: dirs={counts.dirs} files={counts.files} links={counts.links}",
        "",
        f"{ROOT.name}/",
    ]
    text = "\n".join(header + body) + "\n"
    (out_dir / "DK-FULL-TREE-indented.txt").write_text(text)
    print(f"Wrote staging full tree to {out_dir / 'DK-FULL-TREE-indented.txt'} ({counts})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--include-staging", action="store_true", help="Include research-archive/results/organization")
    ap.add_argument("--only", help="Comma-separated shard names to regenerate")
    ap.add_argument("--changed-from", help="Git ref; only regenerate shards touched since this ref")
    ap.add_argument("--out-staging", action="store_true", help="Also write local full tree under organization/")
    args = ap.parse_args()

    only: set[str] | None = None
    if args.only:
        only = {x.strip() for x in args.only.split(",") if x.strip()}
    if args.changed_from:
        changed = changed_top_level_shards(args.changed_from)
        if not changed:
            print("No affected shards for changed paths; refreshing manifest/viewer only.")
            only = set()  # skip shard bodies; still rewrite viewer/readme/manifest from existing?
            # If nothing changed, still ensure viewer/readme exist and refresh manifest from existing metas
            write_viewer()
            write_readme()
            # rebuild manifest from existing meta files
            metas = []
            for p in sorted(SHARDS.glob("*.meta.json")):
                metas.append(json.loads(p.read_text()))
            manifest = {
                "generated_at": now_iso(),
                "root": str(ROOT),
                "include_staging": False,
                "exclude_dirs": sorted(DEFAULT_EXCLUDE_DIRS),
                "shard_count": len(metas),
                "totals": {
                    "dirs": sum(m["dirs"] for m in metas),
                    "files": sum(m["files"] for m in metas),
                    "links": sum(m["links"] for m in metas),
                },
                "shards": metas,
            }
            (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
            (OUT / "manifest.js").write_text(
                "window.DK_REPO_TREE_MANIFEST = " + json.dumps(manifest, indent=2) + ";\n"
            )
            print(json.dumps({"updated_shards": [], "shard_count": len(metas)}, indent=2))
            return
        only = changed if only is None else (only & changed)
        print("Updating shards:", ", ".join(sorted(only)))

    write_viewer()
    write_readme()
    # When only is empty set from changed-from with no changes, handled above.
    # When only is a non-empty subset, generate those + rebuild full manifest from all metas after.
    if only is not None and len(only) > 0:
        generate(include_staging=args.include_staging, only=only)
        # Rebuild manifest from all meta files so INDEX stays complete
        metas = [json.loads(p.read_text()) for p in sorted(SHARDS.glob("*.meta.json"))]
        metas.sort(key=lambda m: m["name"].lower())
        total_dirs = sum(m["dirs"] for m in metas)
        total_files = sum(m["files"] for m in metas)
        total_links = sum(m["links"] for m in metas)
        manifest = {
            "generated_at": now_iso(),
            "root": str(ROOT),
            "include_staging": args.include_staging,
            "exclude_dirs": sorted(DEFAULT_EXCLUDE_DIRS),
            "shard_count": len(metas),
            "totals": {"dirs": total_dirs, "files": total_files, "links": total_links},
            "shards": metas,
        }
        (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (OUT / "manifest.js").write_text(
            "window.DK_REPO_TREE_MANIFEST = " + json.dumps(manifest, indent=2) + ";\n"
        )
        # refresh INDEX
        index_lines = [
            "# Repository tree (split shards)",
            "",
            f"Generated: `{manifest['generated_at']}`",
            "",
            f"Totals: **{total_dirs}** dirs, **{total_files}** files, **{total_links}** symlinks across **{len(metas)}** shards.",
            "",
            "## Shards",
            "",
            "| Shard | Files | Dirs | Links | Lines |",
            "|---|---:|---:|---:|---:|",
        ]
        for m in metas:
            index_lines.append(
                f"| [`{m['name']}`]({m['file']}) | {m['files']} | {m['dirs']} | {m['links']} | {m['lines']} |"
            )
        index_lines += ["", "Open `viewer.html` to browse.", ""]
        (OUT / "INDEX.md").write_text("\n".join(index_lines))
    else:
        manifest = generate(include_staging=args.include_staging, only=None)

    if args.out_staging or args.include_staging:
        write_staging_full(ROOT / "organization" / "local-tree")

    print(
        json.dumps(
            {
                "out": str(OUT),
                "shard_count": manifest.get("shard_count") if isinstance(manifest, dict) else None,
                "totals": manifest.get("totals") if isinstance(manifest, dict) else None,
                "updated_shards": sorted(only) if only is not None else "all",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
