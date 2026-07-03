# Repository layout

**`main` is AgentFlow** — the governance-first agentic framework. This branch
contains only AgentFlow product code, docs, and tests.

## What lives on `main`

| Path | Purpose |
| --- | --- |
| `agentflow/` | Runtime, `.af` language, graph execution architecture |
| `life/` | Life framework maps, composites, operational specs |
| `docs/` | Technical guide, MkDocs site, execution architecture |
| `examples/` | Runnable `.af` programs and runbooks |
| `tests/` | Pytest suite (201+ tests) |

## What does **not** belong on `main`

Crypto research, Bitcoin puzzle solvers, and chat apps were developed on
**separate branches** in this repository historically. They are **not** part of
AgentFlow and must not be merged to `main`.

| Topic | Correct home | Distinguished-kangaroo branches (archived) |
| --- | --- | --- |
| **Corgi Cafe chat** | [github.com/escache/corgi-chat](https://github.com/escache/corgi-chat) | `cursor/corgi-cafe-chat-room-138a`, `cursor/fix-chat-persistence-138a`, `cursor/migrate-to-corgi-chat-138a` |
| **Pollard kangaroo / ECDLP** | `crypto-research` topic branches (do not merge to main) | `cursor/kangaroo-solve-pipeline-bc2c`, `cursor/ecdlp-reduction-research-0faf`, `cursor/run-forward-0faf`, `cursor/aranyn-solve-0faf` |
| **Puzzle / synthesis research** | `crypto-research` topic branches | `cursor/synthesis-puzzle71-0faf`, `cursor/bit-length-sequence-refs-0faf`, `cursor/continue-traces-0faf` |
| **OSINT / other experiments** | Separate branches or repos | `cursor/osint-workflow-dashboard-ffc7`, `cursor/deobfuscate-nevercast-404-loader-3e26`, etc. |

## AgentFlow pull requests (merged to `main`)

| PR | Content |
| --- | --- |
| #14–#21 | `.af` language, governance, life framework, CLI |
| #25 | MkDocs documentation site |
| #28 | Executable graph / execution architecture |

## Clone AgentFlow

```bash
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
# main is AgentFlow — no branch switch needed
pip install -e ".[dev,docs,graph]"
python3 -m agentflow welcome
```

## Rename recommendation

This repository is named `distinguished-kangaroo` (historical crypto origin) but
`main` is now **AgentFlow**. Consider renaming the GitHub repository to
`agentflow` under Settings → General → Repository name.

## Crypto branch workflow (if you need that work)

```bash
git fetch origin cursor/kangaroo-solve-pipeline-bc2c
git checkout cursor/kangaroo-solve-pipeline-bc2c
# work on crypto — never merge to main
```

Chat work should be done in **escache/corgi-chat**, not here.
