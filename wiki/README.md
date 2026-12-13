# `wiki/` — the repository knowledge base

Markdown pages describing every workstream in this monorepo and every branch that
has not merged into `main`. Start at [`Home.md`](Home.md).

The directory is laid out so it can be read two ways:

* **In the repository**, where relative links like `[Glossary](Glossary.md)` resolve
  in GitHub's file browser.
* **As a GitHub Wiki**, where the same links resolve because gollum strips the
  `.md` suffix, and `_Sidebar.md` / `_Footer.md` become the wiki chrome.

## Layout

| Path | Contents |
| --- | --- |
| `Home.md` | Entry point, workstream index, status board |
| `Getting-Started.md`, `Repository-Map.md`, `Glossary.md` | Orientation |
| `Evidence-and-Claims.md` | Which research claims are proven, heuristic, or retracted |
| `Testing-and-CI.md` | How to run the suite and what CI actually does |
| `Kangaroo-and-C-Theory.md` … `OSINT-Dashboard.md` | One page per workstream |
| `Unmerged-Work.md`, `Branch-Catalog.md` | **Generated** branch catalogues |
| `Branch-*.md` | One deep-dive page per unmerged branch |
| `_data/pull_requests.json` | Cached pull-request metadata for offline regeneration |

## Regenerating the catalogues

```bash
python3 scripts/gen_wiki_branch_catalog.py --refresh-prs   # refetch PRs via `gh`
python3 scripts/gen_wiki_branch_catalog.py                 # offline, uses the cache
python3 scripts/gen_wiki_branch_catalog.py --check         # non-zero exit if stale
```

A branch never catalogues itself — the generator skips whichever branch it is run
from, since that branch is unmerged by construction and drops out as soon as it
lands.

The generator needs full remote refs. If `origin/main` is missing:

```bash
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
```

## Checks

```bash
python3 -m pytest -q tests/test_wiki_knowledge_base.py
```

This verifies that every internal link resolves, that every unmerged branch has a
`Branch-*.md` page, and that the sidebar lists every non-generated page.

## Publishing to the GitHub Wiki

The wiki is a separate git repository. To mirror this directory into it:

```bash
git clone https://github.com/escache/distinguished-kangaroo.wiki.git /tmp/dk-wiki
rsync -a --delete --exclude .git wiki/ /tmp/dk-wiki/
cd /tmp/dk-wiki && git add -A && git commit -m "Sync wiki from main" && git push
```

Enable the wiki under **Settings → Features → Wikis** first; the `.wiki.git`
remote does not exist until then.
