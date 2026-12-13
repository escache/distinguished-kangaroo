# Repo tree docs (PR-friendly)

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
