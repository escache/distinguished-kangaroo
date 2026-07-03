# Repository

**Canonical home:** [github.com/escache/agentflow](https://github.com/escache/agentflow)

This repository contains **AgentFlow only** — the governance-first agentic
framework for verifiable autonomous execution.

## Clone

```bash
git clone https://github.com/escache/agentflow.git
cd agentflow
pip install -e ".[dev,docs,graph]"
python3 -m agentflow welcome
```

## What's in this repo

| Path | Purpose |
| --- | --- |
| `agentflow/` | Runtime, `.af` language, graph execution architecture |
| `life/` | Life framework maps, composites, operational specs |
| `docs/` | Technical guide, MkDocs site, execution architecture |
| `examples/` | Runnable `.af` programs and runbooks |
| `tests/` | Pytest suite (201+ tests) |

## Related repositories

| Repo | Purpose |
| --- | --- |
| [escache/agentflow](https://github.com/escache/agentflow) | **This project** (you are here) |
| [escache/corgi-chat](https://github.com/escache/corgi-chat) | Chat application (separate product) |
| [escache/distinguished-kangaroo](https://github.com/escache/distinguished-kangaroo) | Archived crypto-research branches only — **do not use for AgentFlow** |

## Documentation

- [Getting started](NEW_USER.md)
- [Technical guide](TECHNICAL_GUIDE.md)
- [Execution architecture](EXECUTION_ARCHITECTURE.md)
- [Executable graph spec](EXECUTABLE_SPEC.md)
- Build docs: `pip install -e ".[docs]" && mkdocs serve`

## Contributing

All AgentFlow development happens on `main` in **escache/agentflow**. Crypto,
puzzle, and chat work belong in their respective repositories — not here.
