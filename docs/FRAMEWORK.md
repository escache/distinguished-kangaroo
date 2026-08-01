# AgentFlow: Governance-First Agentic Framework

AgentFlow is a **governance-first agentic framework** for production autonomous
systems. Models and planners are pluggable; **policy, gates, and audit are not**.

Where LangGraph/CrewAI optimize for multi-agent LLM orchestration, AgentFlow
optimizes for **verifiable autonomous execution** — every action passes through
declarative policy, runtime gates, and a tamper-evident ledger.

## The problem

Teams deploying AI agents in production face the same gap:

1. **No enforceable policy** — "don't run `rm -rf`" is a prompt, not a control.
2. **No proof of what ran** — logs are mutable; compliance needs evidence.
3. **Verification is cosmetic** — tests pass on stubs; gates aren't enforced uniformly.

AgentFlow treats these as **framework primitives**, not product afterthoughts.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Authoring: .af programs · runbooks · architecture specs      │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Compile: Spec + ProcessRegistry + guard + policy metadata  │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Plan: FlowPlanner · DagPlanner · LLMPlanner · PolicyAware   │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Execute: Harness (policy pre-check → action → gate → retry) │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Record: RunStore hash chain · policy decisions · dashboard  │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  Export: compliance reports · signed evidence bundles        │
└─────────────────────────────────────────────────────────────┘
```

## Core primitives

| Primitive | Role |
| --- | --- |
| **Policy** | Declarative allow/deny before execution (shell patterns, step types, required gates) |
| **Gate** | Postcondition predicates enforced after every action (AND semantics) |
| **Harness** | Unified runtime: policy → process → gate → retry → trace |
| **Ledger** | SQLite hash chain; tamper detection via `verify_chain()` |
| **`.af` language** | Human/agent-authored verified action graphs |
| **Evidence bundle** | Zip export: run + integrity + policy + optional HMAC signature |

## Differentiation vs "leading" agent frameworks

| Capability | LangGraph / CrewAI | AgentFlow |
| --- | --- | --- |
| Multi-agent chat | Core focus | Not the wedge |
| LLM integrations | Built-in | Pluggable callbacks |
| **Runtime policy enforcement** | External / DIY | **Built-in** |
| **Tamper-evident audit trail** | Via third parties | **Built-in** |
| **Syntactic verification gates** | DIY | **First-class in `.af`** |
| Dependency-free / offline CI | Rare | **Default** |
| Ops runbooks with real shell/HTTP | DIY | **Built-in step types** |

## Quick start (governed deploy)

```bash
pip install -e ".[dev]"

# Run a 6-stage .af deploy pipeline (policy + gates + persistence)
python3 -m agentflow harness examples/deploy.af

# Compile-time gate validation
python3 -m agentflow typecheck examples/deploy.af

# Full governance walkthrough (deploy, fail, verify, anchor, evidence)
bash examples/governance_demo.sh

# Query the audit ledger
python3 -m agentflow runs --limit 5

# Resume a run paused for human approval
python3 -m agentflow resume <run_id> --by oncall

# Anchor chain head externally (file or HTTP POST)
python3 -m agentflow anchor <run_id> /tmp/anchor.json

# Export signed evidence (set AGENTFLOW_SIGNING_KEY for HMAC)
python3 -m agentflow runs --id <run_id> --export reports/evidence.zip --bundle

# Live governance console (enable auth in agentflow.toml for production)
python3 -m agentflow dashboard --serve
```

## Configuration

```toml
[policy]
path = "examples/policies/default.toml"

[auth]
require = false
api_keys = ["change-me-in-production"]

[setup]
persist_harness = true   # .af / harness runs → audit store
```

Set `AGENTFLOW_API_KEYS=key1,key2` for dashboard admin routes.

## Language + runbooks

- **`.af`** — source language for verified action graphs ([`docs/LANGUAGE.md`](LANGUAGE.md))
- **Runbook JSON** — ops recipes with shell/http/check/webhook steps
- **TOML spec** — compiled IR (includes `impl` + `gates`)

Both compile to the same harness runtime.

## Roadmap (framework)

1. ~~**Human-in-the-loop approval gates**~~ — pause run, record signer, `agentflow resume` (v1.1)
2. ~~**External ledger anchor**~~ — `agentflow anchor` to file or HTTP endpoint (v1.1)
3. ~~**Policy in `.af`**~~ — `policy:` on components
4. ~~**Agent emission**~~ — `agentflow emit` with typecheck repair loop (v1.1)
5. **MCP / tool adapter** — `PolicyWrappedTool` (initial); full MCP server next
6. **Distributed workers** — harness activities on Temporal-style backends
7. **Conditional gates** — branching workflows in `.af`

## Reference: autonomous dev agent patterns

[`examples/autonomous_dev_agent.py`](../examples/autonomous_dev_agent.py) demonstrates
the same orchestration ideas applied to a TypeScript codebase:

- `AgentComponent` lifecycle hooks
- Batch fix → single compiler gate → revert on regression
- Git branch safety net
- `CycleEngine` with structured JSON reports
- Pluggable external implementer via `DEV_AGENT_SPAWN_CMD` (no vendor lock-in)
- **`--persist`** / `AGENTFLOW_PERSIST_DEV_AGENT` writes each cycle to the RunStore

## Positioning

> AgentFlow is the control plane for autonomous agents: every action is
> policy-checked, gate-verified, hash-chained, and exportable as compliance
> evidence. Use any model; trust the runtime.

See also: [`README.md`](../README.md) · [`docs/TECHNICAL_GUIDE.md`](TECHNICAL_GUIDE.md) · [`docs/CLI.md`](CLI.md)
