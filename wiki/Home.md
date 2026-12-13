# distinguished-kangaroo knowledge base

`escache/distinguished-kangaroo` is a research monorepo. It started as a Pollard
kangaroo pipeline for the Bitcoin puzzle addresses and accumulated five more
workstreams around it — weak-entropy key recovery, GPU deployment tooling, an
agentic harness framework, a classical Shor simulator, and two small web apps.
Nothing here shares a build system; each workstream is independent and can be
read on its own.

This knowledge base covers **both** the code on `main` and the
[14 branches that never merged](Unmerged-Work.md) — several of which contain the
most interesting negative results in the repository.

## Start here

| If you want to… | Read |
| --- | --- |
| Get the code running | [Getting started](Getting-Started.md) |
| Find out where something lives | [Repository map](Repository-Map.md) |
| Understand the vocabulary | [Glossary](Glossary.md) |
| Know which claims are actually proven | [Evidence and claims](Evidence-and-Claims.md) |
| Run the tests | [Testing and CI](Testing-and-CI.md) |
| See what is in flight | [Unmerged work](Unmerged-Work.md) |

## Workstreams

| Workstream | What it is | Page |
| --- | --- | --- |
| Kangaroo / C-Theory | Pollard kangaroo solver plus the cubic "C-Theory" decomposition (exact encoding; hunt speedup retracted) | [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md) · [Architecture diagram](../docs/ctheory-diagram.md) |
| Weak entropy | Recovering keys from broken wallet PRNGs (Milk Sad, Profanity, Randstorm, …) | [Weak-entropy research](Weak-Entropy-Research.md) |
| GPU deployment | RCKangaroo/PSCKangaroo builds, RunPod and Vultr orchestration, cost modelling | [GPU deployment](GPU-Deployment.md) |
| AgentFlow | Governance-first agentic harness: `.af` language, policy gates, tamper-evident run ledger, dashboard | [AgentFlow](AgentFlow.md) |
| shor_sim | Self-improving classical simulation of Shor's algorithm plus quantum resource estimates | [Shor simulation](Shor-Simulation.md) |
| Corgi Cafe chat | Node + Socket.io chat server with a React client | [Corgi Cafe chat](Corgi-Cafe-Chat.md) |
| OSINT dashboard | Static, offline workflow dashboard for investigations | [OSINT dashboard](OSINT-Dashboard.md) |

## Status board

Facts as recorded on `main` (`data/puzzle_targets.csv`, `README.md`):

| Target | Status | Notes |
| --- | --- | --- |
| Puzzles #1–#130 (82 keys) | solved | Corpus used for every backtest in the repo |
| Puzzle #135 | unsolved on `main` | A [draft branch claims a verified key](Branch-cursor-puzzle135-solution-c7e2.md); it has not landed |
| Puzzles #140, #145, #150, #155, #160 | unsolved, pubkey known | Classical kangaroo eligible |
| Puzzle #71 | unsolved, address only | No pubkey, so kangaroo does not apply |
| Block 1 coinbase key `w` | unsolved | Constants in `kangaroo_solver/block1.py` |

Read [Evidence and claims](Evidence-and-Claims.md) before quoting any speedup
number from this repo: the headline C-Theory speedup is **retracted** on `main`
(see [`output/PUZZLE_STATUS_NOTE.md`](../output/PUZZLE_STATUS_NOTE.md) and
[`docs/ctheory-diagram.md`](../docs/ctheory-diagram.md)).

## Two things that will surprise you

1. **`AGENTS.md` describes only AgentFlow.** It says this is "a dependency-free
   Python 3.10+ agentic harness framework", which is true of the `agentflow/`
   package and false of the repository. The crypto workstream needs `coincurve`,
   `numpy`, `scipy` and `sympy`.
2. **`MIGRATED.md` says AgentFlow moved out.** The canonical copy is
   [escache/agentflow](https://github.com/escache/agentflow); the `agentflow/`
   package here is a reference copy that `.github/workflows/sync-to-agentflow.yml`
   force-pushes downstream on every push to `main`.

## Maintaining this knowledge base

The two catalogue pages are generated:

```bash
python3 scripts/gen_wiki_branch_catalog.py --refresh-prs   # needs `gh`
python3 scripts/gen_wiki_branch_catalog.py                 # offline, uses cache
python3 scripts/gen_wiki_branch_catalog.py --check         # CI-style staleness check
```

`tests/test_wiki_knowledge_base.py` checks that every internal link resolves and
that every unmerged branch has a page. See [`wiki/README.md`](README.md) for how
to publish this directory to the GitHub Wiki.
