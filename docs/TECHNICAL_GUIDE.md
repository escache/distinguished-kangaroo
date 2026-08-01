# AgentFlow Technical Guide

**Version 0.1.0** · Python ≥ 3.11 · dependency-free runtime

This document is the canonical technical reference for AgentFlow: a
**governance-first control plane** for autonomous systems. It describes
architecture, data models, compilation, execution, audit, and extension points.

For a five-minute hands-on introduction, see [NEW_USER.md](NEW_USER.md). For
`.af` syntax details, see [LANGUAGE.md](LANGUAGE.md).

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [System context](#2-system-context)
3. [Architecture](#3-architecture)
4. [Core concepts](#4-core-concepts)
5. [Authoring formats](#5-authoring-formats)
6. [Compilation pipeline](#6-compilation-pipeline)
7. [Runtime execution](#7-runtime-execution)
8. [Governance and trust](#8-governance-and-trust)
9. [Life framework integration](#9-life-framework-integration)
10. [Configuration](#10-configuration)
11. [Operations](#11-operations)
12. [Python API](#12-python-api)
13. [Extension points](#13-extension-points)
14. [Security considerations](#14-security-considerations)
15. [Limitations and roadmap](#15-limitations-and-roadmap)
16. [Appendix A — Repository map](#appendix-a-repository-map)
17. [Appendix B — Glossary](#appendix-b-glossary)

---

## 1. Executive summary

AgentFlow answers a production question that multi-agent LLM frameworks leave open:
**how do you prove what an autonomous system did, under what policy, with
verifiable postconditions?**

The framework provides:

| Capability | Mechanism |
| --- | --- |
| **Declarative programs** | `.af` language — components, flows, gates |
| **Unified runtime** | Harness — policy → action → gate → retry → trace |
| **Tamper-evident audit** | SQLite RunStore with per-step hash chain |
| **Ops recipes** | Runbook JSON — shell, HTTP, webhook, check steps |
| **Architecture import** | Heuristic parser for loose notes → Spec |
| **Life framework** | Maps and composites → directing or operational `.af` |

**Design principle:** models and planners are pluggable; **policy, gates, and the
ledger are not.**

AgentFlow is intentionally **dependency-free** (stdlib only). It runs offline in
CI without API keys. Network integrations dry-run when environment variables are
unset.

---

## 2. System context

### 2.1 Problem domain

Teams deploying AI agents in regulated or high-stakes environments need:

1. **Enforceable policy** — not prompt-level guidance.
2. **Immutable evidence** — what ran, in what order, with what outcome.
3. **Uniform verification** — gates enforced by the runtime, not optional tests.

AgentFlow treats policy, gates, and audit as **framework primitives**.

### 2.2 Positioning

| Layer | Examples | AgentFlow role |
| --- | --- | --- |
| Cognition / orchestration | LangGraph, CrewAI, AutoGen | Pluggable via `LLMPlanner`, `LLMAgent` |
| **Control plane** | — | **AgentFlow** — policy, gates, ledger, `.af` |
| Infrastructure | Kubernetes, Temporal | Future distributed workers (roadmap) |

AgentFlow is the **governance substrate** beneath any model or planner.

### 2.3 Non-goals (v0.1)

- Multi-agent chat orchestration as a primary product surface.
- Hosted SaaS or managed cloud (self-hosted / embedded library).
- General-purpose programming language (`.af` is a verified action-graph DSL).
- Full operational coverage of all 24 life-framework sections (§1–§2 only).

---

## 3. Architecture

### 3.1 Layered view

```
┌──────────────────────────────────────────────────────────────────┐
│  AUTHORING                                                        │
│  .af programs · runbook JSON · architecture notes · life maps   │
└────────────────────────────┬─────────────────────────────────────┘
                             │ parse / compile
                             ▼
┌──────────────────────────────────────────────────────────────────┐
│  IR + REGISTRY                                                    │
│  Spec (components, flows) · ProcessRegistry · guard · policy meta │
└────────────────────────────┬─────────────────────────────────────┘
                             │ plan (optional)
                             ▼
┌──────────────────────────────────────────────────────────────────┐
│  PLANNING                                                         │
│  FlowPlanner · DagPlanner · LifeSectionPlanner · LLMPlanner        │
└────────────────────────────┬─────────────────────────────────────┘
                             │ execute
                             ▼
┌──────────────────────────────────────────────────────────────────┐
│  HARNESS                                                          │
│  policy pre-check → process fn → gate guard → retry → trace       │
└────────────────────────────┬─────────────────────────────────────┘
                             │ persist
                             ▼
┌──────────────────────────────────────────────────────────────────┐
│  LEDGER + EVIDENCE                                                │
│  RunStore (hash chain) · dashboard · anchor · signed bundles       │
└──────────────────────────────────────────────────────────────────┘
```

### 3.2 Two execution layers (by design)

| Layer | Modules | Purpose |
| --- | --- | --- |
| **Code-gen** | `orchestrator.py`, `agents.py` | Agents *write code* per component; `Verifier` gates output |
| **Runtime** | `harness.py`, `agent.py`, `steptypes.py` | Registered process functions *execute* against shared context |

Most production paths use the **runtime layer**. Code-gen bootstraps implementations.

### 3.3 Single runtime, multiple sources

All authoring formats compile to the same artifacts:

- `Spec` — components and flows
- `ProcessRegistry` — one `ProcessFn` per action
- `Guard` — postcondition predicates (from `.af` gates)
- `Harness` — executor

This unifies `.af` programs, TOML IR, runbook JSON, and scaffolded packages.

---

## 4. Core concepts

### 4.1 Component

A **component** is a named action with a contract:

| Field | Required | Role |
| --- | --- | --- |
| `name` | yes | Canonical action identifier |
| `responsibility` | yes (`.af`) | Human-readable purpose |
| `depends_on` | no | Ordering / DAG edges |
| `verify` | no | Design-time contract note |
| `do` / `impl` | no | Implementation (`ProcessFn` source) |
| `produces` | no | Context schema for downstream gates |
| `gate` | no | Runtime postconditions (AND semantics) |
| `policy` | no | Allowed policy environments |
| `approve` | no | Human approval token before execution |

Defined in `agentflow/schema.py` as `Component`; authored in `.af` as
`component { … }`.

### 4.2 Flow

A **flow** is an ordered pipeline of component names:

```af
flow deploy(version: string = "1.4.2") {
  set_version -> run_tests -> build -> deploy -> health
}
```

Flows may declare **typed parameters** resolved at runtime via `--param`.

### 4.3 Process function

A **process function** has signature `(RunContext) -> ProcessResult`.

- Exactly one canonical function per action.
- Alias resolution: `AUDIT`, `Audit`, `Audits` → single registry entry.
- Implemented by `steptypes` builders, `life()` adapters, or scaffold stubs.

### 4.4 RunContext (blackboard)

`RunContext` (`agentflow/context.py`) is the shared execution state:

| Field | Purpose |
| --- | --- |
| `state` | Key-value store; step outputs under step id (e.g. `build.exit`) |
| `params` | Flow parameters from CLI `--param` |
| `completed` | Set of finished action names |
| `artifacts` | Named artifacts |
| `history` | Ordered execution history |

Steps reference prior output via **dotted refs**: `run_tests.exit`, `build.stdout`.

### 4.5 ProcessRegistry

`ProcessRegistry` (`agentflow/registry.py`) maps action names → `ProcessFn`.

Built from:

- `.af` compilation (`af_compile.py`)
- Runbook step types (`runbook.py` → `steptypes.py`)
- Scaffold generation (`scaffold.py`) — stubs setting `{name}.done`
- Custom Python modules (`ProcessRegistry.from_module`)

### 4.6 Harness

`Harness` (`agentflow/harness.py`) executes flows or the full dependency DAG:

```
for each action in order:
    policy pre-check
    if approve required and not satisfied → pause (pending)
    run ProcessFn (with retries)
    run guard (gate predicates)
    record to Tracer
```

Returns `HarnessReport` with per-action `ActionOutcome`.

### 4.7 RunStore (ledger)

`RunStore` (`agentflow/runstore.py`) persists runs and steps to SQLite.

Each step includes `prev_hash` and `hash` forming a **tamper-evident chain**.
`verify_chain(run_id)` recomputes hashes and reports the first broken link.

### 4.8 Policy

`PolicyDocument` (`agentflow/policy.py`) defines allow/deny rules evaluated
**before** each action:

- Environment tag (`production`, `staging`, …)
- Denied step types or action names
- Shell command patterns (allow/deny globs)
- `require_gates` — reject components without gates in strict environments

Loaded from TOML (default: `examples/policies/default.toml`).

---

## 5. Authoring formats

### 5.1 `.af` — source language (recommended)

Human- and agent-authored **verified action graphs**. Full specification:
[LANGUAGE.md](LANGUAGE.md).

**Stdlib `do` forms (v1):**

| Form | Behavior |
| --- | --- |
| `set(key = "value")` | Write to context |
| `set(key = $param)` | Resolve flow param or ref |
| `shell("cmd")` | Subprocess; records `exit`, `stdout`, `stderr` |
| `life("ADAPTER")` | Life operational adapter (real local I/O) |
| `check(ref == value)` | Assert context condition |
| `noop()` | Record only; gates still enforced |

**Not yet in `.af`:** `http`, `webhook` (available in runbook JSON only).

### 5.2 Runbook JSON — ops recipes

JSON documents with typed steps for operational tasks (deploy, incident).

```json
{
  "name": "deploy_service",
  "steps": [
    { "id": "run_tests", "type": "shell", "params": { "cmd": "pytest -q" } },
    { "id": "health", "type": "http", "params": { "url": "$env:HEALTH_CHECK_URL" } }
  ]
}
```

**Step types:** `shell`, `http`, `check`, `set`, `webhook`, `noop`.

Template resolution: `{{step.field}}`, `$env:VAR`, `$step.field`.

When `HEALTH_CHECK_URL` or `SLACK_WEBHOOK_URL` are unset, `http`/`webhook`
**dry-run** (simulated success for offline CI).

### 5.3 TOML spec — compiled IR

`agentflow parse` and `.af` compilation produce TOML containing `impl`, `gates`,
`produces`, and policy metadata. Re-run without re-parsing:

```bash
python3 -m agentflow harness deploy.toml --param version=2.0.0
```

### 5.4 Architecture notes (legacy)

`specs/life_framework.txt` and similar free-form documents import via heuristic
parser (`agentflow/parser.py`). Recovers **structure** (components, flows), not
full semantics. Scaffold generates stub process functions.

Use for scale exploration and `AGENTS.md` export; prefer `.af` for execution.

### 5.5 Life maps

Tree-structured `.map` files compile to directing `.af` via `agentflow life compile`.
See [§ 9 Life framework](#9-life-framework-integration).

---

## 6. Compilation pipeline

### 6.1 `.af` compile path

```
.af source
  → af_parser.parse_text()     # AST: AfProgram
  → af_typecheck.assert_typecheck()  # gate refs, produces, flow order
  → af_compile.compile_program()     # Spec + ProcessRegistry + Guard
  → AfBundle                           # ready for Harness
```

Key modules:

| Module | Role |
| --- | --- |
| `af_parser.py` | Lex/parse components, flows, imports |
| `af_ast.py` | `AfComponent`, `AfFlow`, `AfProgram` |
| `af_typecheck.py` | Accumulated context schema along flows |
| `af_schema.py` | Field definitions for typecheck |
| `af_compile.py` | `do` → `ProcessFn`; gate → guard |
| `af_gates.py` | Predicate evaluation at runtime |

### 6.2 Type checking

Before execution, the compiler validates every `gate` expression:

- Unknown scalar refs → error with `file:line`
- Unknown struct fields (missing `produces`) → error naming the export gap
- `depends_on` violations (stage not yet in flow) → error

```bash
python3 -m agentflow typecheck examples/deploy.af
```

### 6.3 Runbook compile path

```
runbook JSON
  → runbook.load_runbook()
  → runbook.compile_to_spec()    # Spec + registry from steptypes
  → RunbookRunner.run()          # harness + persist each step
```

### 6.4 Life map compile path

```
.map file
  → life_map.compile_map()       # integrated or blueprint dialect
  → .af source (echo stubs or operational life() if authored separately)
  → standard .af compile path
```

---

## 7. Runtime execution

### 7.1 Harness execution loop

For each action in flow or topological DAG order:

1. **Policy pre-check** — `evaluate_pre_action()`; deny → fail fast.
2. **Approval gate** — if `approve:` set, require `AGENTFLOW_APPROVE=<token>` or
   context approval; else status `pending` (resume via `agentflow resume`).
3. **Process execution** — invoke `ProcessFn` up to `max_attempts`.
4. **Guard** — evaluate gate predicates; failure → retry or fail.
5. **Trace** — append structured event to `Tracer`.

### 7.2 Gate semantics

| Predicate form | Example | Meaning |
| --- | --- | --- |
| Comparison | `exit == 0` | Current step field vs literal |
| Cross-step | `run_tests.exit == 0` | Prior step exported field |
| Existence | `exists version` | Ref must not be `None` |
| Substring | `stdout contains "ok"` | String containment |
| Multiple `gate:` lines | — | **All** must pass (AND) |

Gate-only components (no `do`) emit `noop()`; gates enforced via harness guard.

### 7.3 Context and references

Step output is stored under the step id:

```python
ctx.state["build"] = {"exit": 0, "stdout": "...", "stderr": ""}
```

Refs resolve through `steptypes.resolve_ref()`. Templates use `{{build.exit}}`.

### 7.4 Flow vs DAG execution

| Mode | Command | Behavior |
| --- | --- | --- |
| **Flow** | `harness program.af --flow deploy` | Sequential stages only |
| **DAG** | `harness spec.toml --dag` | Full topological order; refuses on cycles |

Run `lint --strict` before `--dag` on large imported specs.

### 7.5 Agent loop

`HarnessAgent` (`agentflow/agent.py`):

1. Planner selects ordered actions for a natural-language goal.
2. Harness executes each action.
3. On failure, re-plan (up to iteration limit).

Planners: `FlowPlanner`, `DagPlanner`, `LifeSectionPlanner`, `LLMPlanner`,
`PolicyAwarePlanner`.

### 7.6 Persistence

When `agentflow.toml` has `[setup] persist_harness = true` (default), harness
runs write to `RunStore` at `[store].path`.

---

## 8. Governance and trust

### 8.1 Policy enforcement

Policy TOML example (`examples/policies/default.toml`):

```toml
[policy]
environment = "production"
require_gates = true

[policy.shell]
deny = ["rm -rf *", "*|*sh"]
allow = ["echo *", "pytest *", "python3 -m pytest *"]
```

Components tag allowed environments:

```af
component run_tests {
  policy: production
  do: shell("pytest -q")
  ...
}
```

Harness rejects the step when active environment ∉ `policy:` list.

### 8.2 Human-in-the-loop approval

```af
component deploy {
  approve: oncall
  ...
}
```

Satisfy via environment `AGENTFLOW_APPROVE=oncall` or approval in context.
Paused runs resume with:

```bash
python3 -m agentflow resume <run_id> --by oncall
```

### 8.3 Tamper-evident ledger

Each persisted step stores:

```
hash = SHA-256(canonical_json(step_fields) + prev_hash)
```

`python3 -m agentflow runs --id <run_id> --verify` recomputes the chain.

### 8.4 External anchor

Export chain head for third-party witness:

```bash
python3 -m agentflow anchor <run_id> /tmp/anchor.json
python3 -m agentflow anchor <run_id> https://witness.example.com/anchor
```

### 8.5 Evidence bundles

```bash
python3 -m agentflow runs --id <run_id> \
  --export reports/evidence.zip --bundle
```

Optional HMAC signature via `AGENTFLOW_SIGNING_KEY`.

### 8.6 Dashboard auth

For production exposure (`host = "0.0.0.0"`):

```toml
[auth]
require = true
api_keys = ["your-key"]
```

Or `AGENTFLOW_API_KEYS=key1,key2`. Protects `/admin` and sensitive API routes.

---

## 9. Life framework integration

The **life framework** is the directing architecture AgentFlow implements. Three
layers:

| Layer | Life concept | AgentFlow artifact |
| --- | --- | --- |
| Action | Checkpoint / verb | `component` with `do` + `gate` |
| Composite | Section flow | `flow` block |
| Section | INITIALIZATION, SECURITY, … | `LifeSectionPlanner` keyword map |

Full detail: [LIFE_FRAMEWORK.md](LIFE_FRAMEWORK.md).

### 9.1 Directing vs operational

| Depth | `do` implementation | Use case |
| --- | --- | --- |
| **Directing** | `shell("echo '[NAME] …'")` from map compile | Structure, audit topology, governance demos |
| **Operational** | `life("ADAPTER")` Python adapters | Real local crypto, memory, gateway work |

### 9.2 Map dialects

| Dialect | File | Scale |
| --- | --- | --- |
| Integrated | `life/map/integrated_system.map` | 59 components, 10 sections |
| Blueprint | `life/map/comprehensive_blueprint.map` | 104 checkpoints, 24 sections |

Relay kinds map to `.af` metadata:

| Map relay | `relay:` value | Gate pattern |
| --- | --- | --- |
| `[Check]` | `check` | exit + stdout contains tag |
| `[Balance]` | `balance` | exit matches predecessor |
| `[Verification Relay]` | `verification_relay` | existence chain |

### 9.3 Operational coverage (v0.1)

| Section | Adapters | Program |
| --- | --- | --- |
| §1 Initialization | ~13 | `life/operational/init_framework.af` |
| §2 Security Matrix | ~13 (promoted sub-steps) | `life/operational/security_matrix.af` |
| §1 → §2 chain | 26 stages | `life/operational/init_security.af` |
| §3–§24 | Not implemented | Directing stubs only |

Workdir: `AGENTFLOW_LIFE_WORKDIR` (default `/tmp/agentflow-life`).

```bash
agentflow life run life/operational/init_security.af \
  --flow init_then_security_operational
```

### 9.4 Canonical composites

Authored under `life/composites/`:

- `security_scan.af` — SCAN → ANALYZE → REPORT → ADJUST
- `init_memory_flow.af` — gateway → buffer verify → key uniform verify
- `scan_detect_respond.af` — incident response chain

---

## 10. Configuration

### 10.1 `agentflow.toml`

Project-root configuration read by all CLI commands:

```toml
[store]
path = "data/runs.db"

[dashboard]
title = "AgentFlow Governance Console"
host = "127.0.0.1"
port = 8000
html = "dashboard.html"

[policy]
path = "examples/policies/default.toml"

[auth]
require = false

[runbooks]
deploy = "examples/deploy_runbook.json"
incident = "examples/incident_runbook.json"
production = "examples/production_incident_runbook.json"

[spec]
path = "specs/life_framework.txt"

[setup]
seed = true
persist_harness = true
```

### 10.2 Environment variables

| Variable | Purpose |
| --- | --- |
| `AGENTFLOW_STORE` | Override SQLite path |
| `AGENTFLOW_DASHBOARD_HOST` / `PORT` | Dashboard bind |
| `AGENTFLOW_API_KEYS` | Comma-separated API keys |
| `AGENTFLOW_APPROVE` | Satisfy `approve:` gates |
| `AGENTFLOW_SIGNING_KEY` | HMAC for evidence bundles |
| `AGENTFLOW_LIFE_WORKDIR` | Life operational adapter state |
| `SLACK_WEBHOOK_URL` | Real webhook delivery |
| `HEALTH_CHECK_URL` | Real HTTP health probes |

Run `python3 -m agentflow env` for masked status.

### 10.3 `.env` bootstrap

Copy `.env.example` → `.env`. Loaded automatically from project root.

---

## 11. Operations

### 11.1 CLI overview

Full command book with captured outputs: [CLI.md](CLI.md).

| Domain | Commands |
| --- | --- |
| Bootstrap | `setup`, `welcome`, `env` |
| Authoring | `parse`, `list`, `lint`, `typecheck`, `emit`, `export`, `scaffold` |
| Execution | `harness`, `agent`, `runbook`, `run`, `life compile`, `life run` |
| Audit | `runs`, `resume`, `anchor` |
| Console | `dashboard`, `admin` |

### 11.2 Typical workflows

**Governed deploy (`.af`):**

```bash
python3 -m agentflow typecheck examples/deploy.af
python3 -m agentflow harness examples/deploy.af --param version=1.4.2
python3 -m agentflow runs --limit 5
```

**Production incident (runbook):**

```bash
python3 -m agentflow runbook --name production --goal "SEV1 payment-api"
python3 -m agentflow runs --id <run_id> --export reports/incident.md
```

**Governance demo (end-to-end):**

```bash
bash examples/governance_demo.sh
```

**Life operational chain:**

```bash
agentflow life run life/operational/init_security.af \
  --flow init_then_security_operational
```

### 11.3 Dashboard

Static HTML:

```bash
python3 -m agentflow dashboard -o dashboard.html
```

Live server + JSON API:

```bash
python3 -m agentflow dashboard --serve --port 8000
# GET /api/runs
# GET /api/runbooks/<name>
# POST /api/admin/execute
```

Admin UI: `http://127.0.0.1:8000/admin`

### 11.4 Admin control plane

Every operation is registered as an **admin action** (CLI ↔ dashboard parity):

```bash
python3 -m agentflow admin list
python3 -m agentflow admin run spec.lint --param input=examples/deploy.af
python3 -m agentflow admin run runs.stats --json
```

Domains: `config`, `env`, `spec`, `harness`, `agent`, `orchestrator`,
`runbook`, `runs`, `dashboard`, `setup`.

### 11.5 CI integration

```bash
pip install -e ".[dev]"
python3 -m pytest -q
python3 -m agentflow typecheck examples/deploy.af
python3 -m agentflow harness examples/hello.af
python3 -m agentflow lint specs/life_framework.txt --strict  # expect cycles on bundled spec
```

Gate `.af` changes:

```yaml
- run: python3 -m agentflow typecheck life/operational/init_security.af
- run: python3 -m agentflow harness examples/deploy_fail.af
  # expect exit code 2
```

---

## 12. Python API

### 12.1 Minimal harness run

```python
from agentflow.af_compile import AfBundle

bundle = AfBundle.load("examples/deploy.af")
ctx = bundle.registry.build_context(params={"version": "1.4.2"})
report = bundle.spec  # use Harness with bundle.spec, bundle.registry, bundle.guard

from agentflow.harness import Harness
from agentflow.context import RunContext

harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
report = harness.run_flow("deploy", RunContext(params={"version": "1.4.2"}))
print(report.summary)
```

### 12.2 Runbook + audit

```python
from agentflow import load_runbook, RunbookRunner, RunStore

store = RunStore("data/runs.db")
runner = RunbookRunner(store=store)
record = runner.run(load_runbook("examples/deploy_runbook.json"))
print(store.verify_chain(record.run_id))
```

### 12.3 Agent goal pursuit

```python
from agentflow import parse_file, Harness, HarnessAgent, FlowPlanner

spec = parse_file("specs/life_framework.txt")
agent = HarnessAgent(Harness(spec), planner=FlowPlanner())
result = agent.achieve("scan analyze and report security")
print(result.plan, result.summary)
```

### 12.4 Custom registry

```python
from agentflow import ProcessRegistry, Harness, parse_file
from agentflow.context import ProcessResult, RunContext

def my_scan(ctx: RunContext) -> ProcessResult:
    return ProcessResult("SCAN", ok=True, output={"findings": []})

registry = ProcessRegistry()
registry.register("SCAN", my_scan)
harness = Harness(parse_file("specs/life_framework.txt"), registry=registry)
```

### 12.5 Life planner

```python
from agentflow.life_planner import LifeSectionPlanner, life_section_for_goal

print(life_section_for_goal("scan analyze security"))  # → "security"
planner = LifeSectionPlanner()
```

---

## 13. Extension points

### 13.1 Custom process functions

Override or extend `ProcessRegistry` entries. Prefer matching `Component.name`
exactly.

### 13.2 Life operational adapters

Add adapters in `agentflow/life_adapters/`:

1. Implement `def adapter_name(ctx: RunContext) -> ProcessResult`.
2. Register in `life_adapters/__init__.py` → `build_life_adapter()`.
3. Reference in `.af`: `do: life("ADAPTER_NAME")`.

Define input/output contract for auto-`produces` validation (roadmap).

### 13.3 Pluggable models

| Seam | Interface | Use |
| --- | --- | --- |
| Code generation | `LLMAgent(complete)` | `complete(prompt) -> str` |
| Planning | `LLMPlanner(complete)` | Model picks actions; falls back to `FlowPlanner` |

### 13.4 Custom guards

```python
def my_guard(action, result, ctx):
    return result.ok, "must succeed"

harness = Harness(spec, guard=my_guard, max_attempts=3)
```

`.af` gates compile to a combined guard via `af_gates.py`.

### 13.5 HTTP transport override

`steptypes` accepts injectable `HttpOpener` for testing or custom TLS.

### 13.6 Exporters

`agentflow export` supports `agents-md`, `markdown`, `mermaid` for agent context
and diagrams.

---

## 14. Security considerations

### 14.1 Shell execution

`shell` steps run via `subprocess` with project policy allow/deny globs. **Do not**
disable policy in production. Review all `.af` and runbook shell commands in CI.

### 14.2 Secrets

- Store webhooks and API keys in `.env` or secret manager — not in source.
- `agentflow env` masks values; ledger may record step output — avoid logging secrets.

### 14.3 Dashboard exposure

Default bind `127.0.0.1`. Enable `[auth].require` before `0.0.0.0`.

### 14.4 Life workdir

Operational adapters write crypto material under `AGENTFLOW_LIFE_WORKDIR`. Treat
as sensitive; restrict filesystem permissions.

### 14.5 Dry-run mode

Unset `HEALTH_CHECK_URL` / `SLACK_WEBHOOK_URL` → no network calls. Explicitly
configure for production probes.

### 14.6 Ledger integrity

Verify chains before accepting evidence:

```bash
python3 -m agentflow runs --id <run_id> --verify
```

### 14.7 Dependency surface

Stdlib only — no transitive supply-chain from PyPI runtime deps. Dev: `pytest`.

---

## 15. Limitations and roadmap

### 15.1 Current limitations

| Area | Limitation |
| --- | --- |
| `.af` stdlib | No `http`/`webhook` in language (runbook only) |
| Control flow | Linear flows; no `if`/`else` branches |
| Life framework | §3–§24 are directing stubs, not operational |
| Parser (notes) | Heuristic; recovers structure not semantics |
| `life()` typing | Manual `produces`; no adapter schema inference |
| Scale | Bundled `life_framework.txt` has dependency cycles for `--dag` |

### 15.2 Roadmap

| Priority | Item | Status |
| --- | --- | --- |
| 1 | `http`/`webhook` in `.af` stdlib | Planned |
| 2 | Operational adapters §3+ | Planned |
| 3 | Conditional gates / branching | Planned |
| 4 | MCP server (`PolicyWrappedTool`) | Partial |
| 5 | Distributed workers | Planned |
| 6 | `.af` as sole authoring path | In progress |

See [FRAMEWORK.md](FRAMEWORK.md) for product positioning updates.

---

## Appendix A — Repository map { #appendix-a-repository-map }

| Path | Responsibility |
| --- | --- |
| `agentflow/af_*.py` | `.af` language: parse, typecheck, compile, gates |
| `agentflow/harness.py` | Runtime executor |
| `agentflow/steptypes.py` | Runbook step implementations |
| `agentflow/runbook.py` | Runbook format → Spec |
| `agentflow/runstore.py` | Tamper-evident SQLite ledger |
| `agentflow/policy.py` | Policy evaluation |
| `agentflow/life_map.py` | Life map → `.af` compiler |
| `agentflow/life_adapters/` | Operational §1–§2 adapters |
| `agentflow/dashboard.py` | HTML + live API + admin |
| `agentflow/admin/` | Unified admin action registry |
| `agentflow/cli.py` | CLI entrypoint |
| `life/` | Maps, composites, operational `.af` |
| `examples/` | Runnable demos and runbooks |
| `tests/` | Pytest suite (~190 tests) |

---

## Appendix B — Glossary { #appendix-b-glossary }

| Term | Definition |
| --- | --- |
| **Action** | Synonym for component/stage in a flow |
| **AfBundle** | Compiled `.af` program: Spec + registry + guard |
| **Directing definition** | Structurally correct `.af` with stub `do` (echo) |
| **Guard** | Post-execution validator; gates compile to guards |
| **Harness** | Policy-aware runtime executor |
| **IR** | Intermediate representation (TOML spec with `impl`) |
| **Ledger** | RunStore SQLite database with hash chain |
| **Life framework** | Directing architecture (initialization, security, memory, …) |
| **Operational adapter** | Real `life()` implementation with local I/O |
| **ProcessFn** | `(RunContext) -> ProcessResult` |
| **Relay** | Life map checkpoint kind (check, balance, verification) |
| **Runbook** | JSON ops recipe executed via RunbookRunner |
| **Spec** | `Component` + `Flow` collection |
| **Verifier** | Code-gen gate on generated source |

---

## Document history

| Version | Date | Notes |
| --- | --- | --- |
| 1.0 | 2026-07-03 | Initial technical guide |

**Related documents:** [Documentation index](README.md) · [Language](LANGUAGE.md) ·
[CLI](CLI.md) · [Life Framework](LIFE_FRAMEWORK.md) · [Framework overview](FRAMEWORK.md)
