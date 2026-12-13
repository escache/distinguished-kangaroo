# History lineages

Two git graphs exist. They are kept separate so neither is rewritten.

## `main` (GitHub)

https://github.com/escache/distinguished-kangaroo

This is the public history. It is **append-only**.

- Through 2026-09-05: PRs #132–#136 (existing GitHub work).
- 2026-12-01: PR #137 overlay — component-solver diagnostics and FUSED \(R_2\) probe-then-complement kangaroo export (`6e8bdf2`, `7e4d0fd`, merge `dd3d429`).
- After that: ledger files and remaining methodology artifacts recorded **on top of** `main`.

Do not force-push. Do not rebase `main`. Do not merge the local reconstructed branch into `main`.

## Local reconstructed working tree

Path: `/home/arialmohan/workspace/projects/distinguished-kangaroo-main`  
Tag: `archive/reconstructed-working-tree-2026-12-01`  
Tip: `72f797f` (36 commits, 36 `refs/notes/research`).

This graph starts from eight 2026-09-13/19 commits that were never on GitHub, then dated mtime/conversation commits. The 2026-08-16 snapshot parents the 2026-09-19 tip, so GitHub would list it after September even with forced author dates. Author is `Codex Research <codex-research@localhost>`.

The readable copy of that graph is:

- `history/archive-commits.md` — tried / happened / notes per commit
- `history/archive-commits.jsonl` — machine-readable rows (local SHAs)
- `history/file-versions.jsonl` — path + blob → local SHA
- `history/timeline.jsonl` — methodology events
- `history/notes/` — git-note bodies as files (GitHub does not render `refs/notes/research`)
- `history/conversation-catalog.tsv` — 4217 atlas rows (source, created, id, title, topics)

Those local SHAs are not GitHub commit SHAs.

## What stays local

- `research-archive/` (~2.1G), `research-results/`, `organization/`
- WIF / private-key dump tables (`output/*wif*`, `*keys.tsv`, combo/points address dumps)
- `papers/evidence_manifest_private.md`
- The reconstructed git objects themselves (not pushed)

## GitHub UI

Tried / happened belongs in commit messages and in `history/archive-commits.md`. Git notes are stored as files under `history/notes/` so they show on github.com.
