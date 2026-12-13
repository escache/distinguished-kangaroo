# `cursor/agentflow-spec-orchestrator-4ee0` — stale branch, nothing to land

| | |
| --- | --- |
| Pull request | [#5 — agentflow: an agentic harness framework](https://github.com/escache/distinguished-kangaroo/pull/5) — **merged 2026-07-02** |
| Commits ahead of merge base | 1 |
| Behind `main` | 290 |
| Files changed vs merge base | **0** |
| Last commit | 2026-07-12, Cursor Agent |

The only unmerged branch without an open pull request, and the only one that
contains no unmerged work.

## What happened

PR #5 introduced AgentFlow and merged on 2026-07-02. Afterwards the branch was
reused: someone pushed a merge commit for PR #10 ("add modular NSV compound
definitions") onto it. That commit is a merge with no unique content — the diff
against the merge base is empty.

Git therefore reports the branch as not contained in `main` (the merge commit
itself is not an ancestor), while the code it carries is already on `main` several
hundred commits ago.

## What to do

Delete it. There is nothing to review, rebase or salvage:

```bash
git push origin --delete cursor/agentflow-spec-orchestrator-4ee0
```

It is listed here so that a future reader who finds it in
[the branch catalogue](Branch-Catalog.md) does not have to repeat this
investigation.

## Related

* [AgentFlow](AgentFlow.md) — what PR #5 introduced
* [Branch catalogue](Branch-Catalog.md)
