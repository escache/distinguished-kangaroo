# AgentFlow

**Governance-first control plane for autonomous systems.**

AgentFlow turns architecture notes and `.af` programs into **verified action graphs**,
executes them through a unified harness with **policy checks** and **runtime gates**,
and persists every step to a **tamper-evident audit ledger**.

!!! quote "Design principle"
    Models are pluggable. Policy, gates, and the ledger are not.

## What you get

| Capability | Mechanism |
| --- | --- |
| Verified programs | [`.af` language](LANGUAGE.md) — components, flows, gates |
| Unified runtime | `Harness` — policy → action → gate → retry → trace |
| Tamper-evident audit | SQLite `RunStore` with per-step hash chain |
| Ops recipes | Runbook JSON — shell, HTTP, webhook, check steps |
| Life framework | Maps → directing or operational `.af` composites |

## Quick start

```bash
pip install -e ".[dev,docs]"
make docs-serve    # open http://127.0.0.1:8000
python3 -m agentflow welcome
python3 -m agentflow harness examples/deploy.af --param version=1.4.2
```

## Documentation map

| Audience | Start here |
| --- | --- |
| New users | [Getting started](NEW_USER.md) |
| Architects | [Technical guide](TECHNICAL_GUIDE.md) |
| Language authors | [.af language reference](LANGUAGE.md) |
| Life framework | [Life framework](LIFE_FRAMEWORK.md) |
| Operators | [CLI command book](CLI.md) |
| Developers | [API reference](reference/agentflow/index.md) (auto-generated) |

## Architecture at a glance

```mermaid
flowchart TB
  subgraph authoring [Authoring]
    AF[".af programs"]
    RB["Runbook JSON"]
    MAP["Life maps"]
  end
  subgraph compile [Compile]
    SPEC["Spec + ProcessRegistry"]
  end
  subgraph runtime [Runtime]
    HARNESS["Harness"]
    POLICY["Policy"]
    GATES["Gates"]
  end
  subgraph record [Record]
    LEDGER["RunStore hash chain"]
    DASH["Dashboard"]
  end
  AF --> SPEC
  RB --> SPEC
  MAP --> AF
  SPEC --> HARNESS
  POLICY --> HARNESS
  HARNESS --> GATES
  HARNESS --> LEDGER
  LEDGER --> DASH
```

## Build this documentation locally

This site is generated with **[MkDocs Material](https://squidfunk.github.io/mkdocs-material/)**
and **[mkdocstrings](https://mkdocstrings.github.io/)** — API pages are auto-generated
from Python source at build time.

```bash
pip install -e ".[docs]"
mkdocs build        # output: site/
mkdocs serve        # live preview at :8000
```
