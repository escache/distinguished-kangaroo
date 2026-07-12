# agentflow

An **agentic harness framework**: turn loose architecture notes into a
machine-readable spec, generate a runnable **process function for every stage and
action**, then plan and execute goals over them with verification gates, retries,
and tracing.

It started from a simple question — *how could an abstract "system framework"
document be useful today for agentic coding?* The answer this repo implements:
agents succeed far more when every action declares its **responsibility,
dependencies, and how it's verified**, when there's **one callable process per
action**, and when a runtime puts a **gate between every step** instead of blindly
trusting the previous one.

## The pipeline

```
raw notes
   │  parse
   ▼
 Spec ──► lint (cycles / orphans / undefined refs)
   │  ├─► export  → AGENTS.md · Markdown · Mermaid
   │  scaffold
   ▼
ProcessRegistry  (one process function per stage/action)
   │  harness (run flows / DAG, with guards · retries · tracing)
   ▼
 Agent  (plan a goal → actions → drive the harness → re-plan on failure)

 ── or, the productizable vertical ──
Runbook (typed shell/http/check steps) → Harness → RunStore (audit trail) → Dashboard (HTML / live)
```

Everything is **dependency-free** and runs fully offline/deterministically, so it
works in CI without API keys. Real models plug in at two seams (`LLMAgent` for
code-gen, `LLMPlanner` for the agent loop).

## Concepts

| Concept | What it is |
| --- | --- |
| **Spec** | `Component`s + `Flow`s parsed from notes; each component has a contract (`kind`, `responsibility`, `depends_on`, `verify`). |
| **Process function** | `(RunContext) -> ProcessResult`. There is exactly one per action; casing/plural variants (`AUDIT`/`Audit`/`Audits`) collapse to a single canonical process via aliases. |
| **ProcessRegistry** | Resolves any action spelling to its process function. |
| **RunContext** | The shared blackboard threaded through a run: state, artifacts, completed set, history. |
| **Harness** | Runtime executor: runs process functions over a flow or the whole dependency DAG, with optional guards, retries, and tracing. |
| **HarnessAgent** | Plans a natural-language goal into an ordered list of actions (via a `Planner`) and drives the harness to achieve it, re-planning on failure. |
| **Tracer** | Structured, ordered events → human timeline or JSON. |

## Quick start (configured)

The repo ships with **`agentflow.toml`** — configure once, use everywhere.

```bash
make setup          # install, seed runbooks, write dashboard.html
make dashboard      # live dashboard on port 8000 (forward in Cursor Ports)
```

Or step by step:

```bash
pip install -e ".[dev]"
python -m agentflow setup
python -m agentflow dashboard --serve    # http://127.0.0.1:8000
open dashboard.html                      # static preview
```

### `agentflow.toml` (edit to taste)

```toml
[store]
path = "data/runs.db"

[dashboard]
title = "Ops Run History"
host = "0.0.0.0"          # use 0.0.0.0 for cloud / port-forwarding
port = 8000
html = "dashboard.html"

[runbooks]
deploy = "examples/deploy_runbook.json"
incident = "examples/incident_runbook.json"

[setup]
seed = true               # run example runbooks on setup
```

Environment overrides: `AGENTFLOW_STORE`, `AGENTFLOW_DASHBOARD_HOST`, `AGENTFLOW_DASHBOARD_PORT`.

### Integration env vars (Slack, health checks)

Copy `.env.example` to `.env` (or set **Cursor Secrets**) to wire real endpoints:

| Variable | Purpose |
| --- | --- |
| `SLACK_WEBHOOK_URL` | Slack incoming webhook for `webhook` runbook steps |
| `HEALTH_CHECK_URL` | Target URL for `http` health probes (e.g. `http://127.0.0.1:8000/api/runs` while the dashboard is live) |

When unset, `webhook` and `http` steps **dry-run** (no network call; HTTP simulates status 200 so gates still pass offline).

```bash
python -m agentflow env          # masked status + suggested HEALTH_CHECK_URL
cp .env.example .env             # then edit with your webhook / health URL
python -m agentflow runbook --name production --goal "SEV1 payment-api"
```

With the dashboard running (`make dashboard`), set `HEALTH_CHECK_URL=http://127.0.0.1:8000/api/runs` for a **real** HTTP health probe against `/api/runs`.

## Install

```bash
pip install -e .          # or: pip install -e ".[dev]" for tests
```

No third-party runtime dependencies (Python 3.10+).

## CLI

```bash
# Parse / inspect
python -m agentflow parse specs/life_framework.txt -o spec.toml
python -m agentflow list  specs/life_framework.txt
python -m agentflow lint  specs/life_framework.txt --strict

# Export agent-ready context / diagrams
python -m agentflow export specs/life_framework.txt -f agents-md -o AGENTS.md
python -m agentflow export specs/life_framework.txt -f mermaid --graph deps

# Generate a process function for EVERY stage/action (editable package)
python -m agentflow scaffold specs/life_framework.txt -o generated

# Execute the process functions (the harness)
python -m agentflow harness specs/life_framework.txt --flow flow_158 --trace
python -m agentflow harness spec.toml --dag

# Let the agent plan + achieve a goal
python -m agentflow agent specs/life_framework.txt \
    --goal "scan analyze and report security" --trace

# (Code-gen path) have an agent scaffold code per component with verify gates
python -m agentflow run specs/life_framework.txt --flow flow_002
```

## Library

```python
from agentflow import (
    parse_file, generate_registry, Harness, HarnessAgent, FlowPlanner, RunContext,
)

spec = parse_file("specs/life_framework.txt")

# One process function per stage/action.
registry = generate_registry(spec)
print(len(registry), "process functions")

# Run a flow through the harness.
harness = Harness(spec)
ctx = RunContext()
report = harness.run_flow("flow_158", ctx)
print(report.summary)
print(harness.tracer.timeline())

# Or give the agent a goal.
agent = HarnessAgent(Harness(spec), planner=FlowPlanner())
result = agent.achieve("scan analyze and report security")
print(result.plan, result.summary)
```

### Scaffolding real implementations

`scaffold` writes an editable package (one module per `kind`) where each function
is a stub you (or an agent) fill in. It exposes a `REGISTRY` you can load back:

```python
import processes                       # the generated package
from agentflow import ProcessRegistry, Harness, parse_file

registry = ProcessRegistry.from_module(processes)
harness = Harness(parse_file("specs/life_framework.txt"), registry=registry)
```

### Runtime guards (definition of done)

A guard runs after each action and can reject it (triggering a retry):

```python
def guard(action, result, ctx):
    ok = result.output is not None
    return ok, "process must produce output"

harness = Harness(spec, guard=guard, max_attempts=3)
```

### Plugging in real models

- **Code-gen:** `LLMAgent(complete)` — any `complete(prompt) -> str` returns code.
- **Planning:** `LLMPlanner(complete)` — the model picks actions; choices are
  validated against the registry and fall back to `FlowPlanner` on error.

## NSVs: modular primitives + pre-built compounds

The parser recovers a node like `BEGIN_GATEWAY_ZERO_TRANSFER` as a single,
opaque component. **NSVs** (node state variables) add the missing layer: define
each segment as an individual **primitive** with a typed I/O *link wrapper*
(`in_type -> out_type`), then declare **compound** NSVs explicitly in a
*definition* as an ordered composition of those primitives. Pre-built compounds
live **alongside** the primitives.

Two properties fall out:

- **Modularity / reuse** — the same `TRANSFER` primitive is defined once and
  reused by every compound that contains it.
- **Compatibility** — every NSV exposes typed ports, so one NSV's output can be
  checked against another's input. That is what lets a compound be *accepted by*
  (chained into) another **compatible** NSV.

```toml
# examples/nsv_definitions.toml (excerpt)
[primitives.BEGIN]
in = "void"          # a source: no input
out = "session"

[primitives.TRANSFER]
in = "channel"
out = "receipt"

[compounds.BEGIN_GATEWAY_ZERO_TRANSFER]
steps = ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]   # in: void, out: receipt

[compounds.BEGIN_GATEWAY]                          # no steps => auto-split on "_"
```

Every NSV (primitive **and** composite) is defined explicitly in the definition
for *distinguishment*, and that single source of truth materializes two ways: an
explicit **technical reference** (`nsv export`) and editable **code patterns**
(`nsv scaffold`).

```bash
python -m agentflow nsv list     examples/nsv_definitions.toml
python -m agentflow nsv validate examples/nsv_definitions.toml   # checks ports/refs
python -m agentflow nsv show     examples/nsv_definitions.toml BEGIN_GATEWAY_ZERO_TRANSFER
python -m agentflow nsv run      examples/nsv_definitions.toml BEGIN_GATEWAY_ZERO_TRANSFER --trace

# Explicit technical reference (every NSV + composite, ports, decomposition, compatibility)
python -m agentflow nsv export   examples/nsv_definitions.toml -f md   -o NSV_REFERENCE.md
python -m agentflow nsv export   examples/nsv_definitions.toml -f json

# Editable code patterns: one typed I/O-wrapper stub per primitive,
# one composition function per composite, plus a loadable REGISTRY.
python -m agentflow nsv scaffold examples/nsv_definitions.toml -o generated
```

An NSV definition exists for **every** node in the bundled spec. Regenerate it
from `specs/life_framework.txt` (each unique `_` segment + single-token name
becomes a primitive; every multi-segment name a composite):

```bash
python -m agentflow nsv derive    specs/life_framework.txt -o specs/life_framework_nsv.toml
python -m agentflow nsv validate  specs/life_framework_nsv.toml    # 340 primitives, 384 composites
python -m agentflow nsv run       specs/life_framework_nsv.toml BEGIN_GATEWAY_ZERO_TRANSFER
```

The committed `specs/life_framework_nsv.toml` covers all 666 names (384
composites + 340 primitives). Derived ports are permissive placeholders
(`in = "any"`, `out` named after the token) since the source notes carry no port
semantics — refine them by editing the file.

```python
from agentflow import NSVDefinitions, Harness, RunContext

defs = NSVDefinitions.load("examples/nsv_definitions.toml")
assert defs.validate() == []                       # adjacent ports are compatible
defs.decompose("BEGIN_GATEWAY_ZERO_TRANSFER")      # ['BEGIN','GATEWAY','ZERO','TRANSFER']
defs.ports_of("BEGIN_GATEWAY_ZERO_TRANSFER")       # ('void', 'receipt')

# "Accepted by other compatible NSVs": a receipt-producer feeds a receipt-consumer.
defs.compatible("BEGIN_GATEWAY_ZERO_TRANSFER", "VERIFY_ARCHIVE")   # True
defs.compatible_consumers("BEGIN_GATEWAY_ZERO_TRANSFER")           # ['VERIFY', 'VERIFY_ARCHIVE']

# Compounds + primitives are both runnable; run a compound as a flow of primitives.
harness = Harness(defs.to_spec(), registry=defs.build_registry())
print(harness.run_flow("BEGIN_GATEWAY_ZERO_TRANSFER", RunContext()).summary)

# Explicit artifacts from the same definition:
defs.to_reference_markdown()              # technical reference (str)
defs.reference_dict()                     # machine-readable reference (dict)
defs.write_package("generated")           # editable code patterns (package)
```

```bash
python examples/run_nsv.py        # the full primitives → compounds → compatibility demo
```

## Runbooks: the productizable wedge

The generic harness is the engine; **runbooks** are the vertical that's worth
money. A runbook is a concrete operational process (deploy, incident response,
compliance check) written as ordered, typed, *real* steps — and every run is
persisted to a queryable **audit trail** (the embryo of a system-of-record and
the seed of a data flywheel).

The generic harness is the engine; **runbooks** are the vertical that's worth
money. Harness/agent commands consume **TOML specs** (``spec.toml``); runbooks
stay **JSON** for ops interchange.

Built-in step types (standard library only): `shell`, `http`, `check`, `set`,
`webhook` (Slack/generic POST, supports `$env:VAR` and `{{step.field}}` templates),
`noop`. `http` and `webhook` dry-run when their URL env var is unset. Steps write structured output to the shared context, so later steps and
`check` gates can reference earlier results via dotted paths (`build.exit`,
`health.status`).

```jsonc
// examples/deploy_runbook.json (excerpt)
{
  "name": "deploy_service",
  "steps": [
    { "id": "run_tests", "type": "shell", "params": { "cmd": "pytest -q" } },
    { "id": "tests_passed", "type": "check",
      "params": { "ref": "run_tests.exit", "op": "equals", "value": 0 } }
  ]
}
```

Parsed architecture specs for `harness` / `agent` / `scaffold` use TOML instead:

```toml
# spec.toml (excerpt)
[[flows]]
name = "flow_001"
stages = ["DETECT", "ANALYZE", "REPORT"]

[[components]]
name = "DETECT"
kind = "detect"
responsibility = "Detect anomalies"
```

```bash
# Execute by name from agentflow.toml (refreshes dashboard + optional audit export)
python -m agentflow runbook --name production --goal "SEV1 payment-api"
python -m agentflow runbook --name production -v    # step names + logs
python -m agentflow runbook --name production -vv   # full JSON output per step
python -m agentflow runbook --name incident --export reports/incident.md

# Or: make run NAME=production GOAL="SEV1 outage"

# Retrieve a runbook from the live dashboard API and execute it
python -m agentflow dashboard --serve          # terminal 1
python -m agentflow runbook --live production --goal "live retrieval"
# Or fetch any HTTP(S) URL directly:
python -m agentflow runbook http://127.0.0.1:8000/api/runbooks/incident

# Query / export compliance reports
python -m agentflow runs --id <run_id> --export reports/audit.md
```

```python
from agentflow import load_runbook, RunbookRunner, RunStore

store = RunStore("runs.db")
record = RunbookRunner(store=store).run(load_runbook("examples/deploy_runbook.json"))
print(record.summary)                 # run <id> [passed]: 4 passed, ...
print(store.get_run(record.run_id))   # durable, queryable audit record
```

Why this is the wedge: the verification gates + retries + **persisted, queryable
run history** are exactly what regulated/ops teams can't get from "just prompt an
LLM" — and the accumulated run data is what compounds into a moat.

### Dashboard (the system-of-record, made visible)

Render the run history as a self-contained HTML page (inline CSS, no
dependencies), or serve it live with a JSON API:

```bash
# Static HTML file
python -m agentflow dashboard --store runs.db -o dashboard.html

# Live dashboard + JSON API at /api/runs (re-reads the store each request)
python -m agentflow dashboard --store runs.db --serve --port 8000
```

```python
from agentflow import RunStore, write_html
write_html(RunStore("runs.db"), "dashboard.html", title="Ops run history")
```

The dashboard shows run cards (totals by status), an expandable run/step
breakdown with durations and errors, and a **flaky-actions** chart driven by the
accumulated run data.

### Admin control plane (dashboard + CLI parity)

Every user-facing operation is registered as an **admin action** and can be run
from the web UI or the CLI:

```bash
# List all actions (grouped by domain)
python -m agentflow admin list
python -m agentflow admin domains

# Run any action by id with key=value params
python -m agentflow admin run config.show --json
python -m agentflow admin run runbook.validate --param name=deploy
python -m agentflow admin run spec.lint --param input=specs/life_framework.txt
```

With the live dashboard running, open **`/admin`** for dynamic forms, or call
the JSON API directly:

```bash
python -m agentflow dashboard --serve   # terminal 1
curl http://127.0.0.1:8000/api/admin/actions
curl -X POST http://127.0.0.1:8000/api/admin/execute \
  -H 'Content-Type: application/json' \
  -d '{"action":"runs.stats","params":{}}'
```

Domains covered: `config`, `env`, `spec`, `harness`, `agent`, `orchestrator`,
`runbook`, `runs`, `dashboard`, and `setup`.

## Demo

```bash
python examples/run_life_framework.py   # the spec → harness → agent pipeline
python examples/run_runbook.py          # the runbook wedge + audit trail
```

On the bundled `specs/life_framework.txt` this recovers **384 components / 486
flows**, generates **565 process functions** covering **666 action spellings**,
runs flows through the harness, and has the agent plan + achieve a goal.

## Layout

| Path | Purpose |
| --- | --- |
| `agentflow/schema.py` | `Component` / `Flow` / `Spec` data model + JSON |
| `agentflow/parser.py` | Notes → structured spec |
| `agentflow/analysis.py` | Topological order, cycle/orphan detection, `lint` |
| `agentflow/exporters.py` | `AGENTS.md` / Markdown / Mermaid exporters |
| `agentflow/context.py` | `RunContext` blackboard + `ProcessResult` |
| `agentflow/registry.py` | `ProcessRegistry` (canonical names + aliases) |
| `agentflow/scaffold.py` | Catalog + process-function generation (in-memory & on-disk) |
| `agentflow/tracing.py` | `Tracer` + structured run events |
| `agentflow/harness.py` | Runtime executor (flows + DAG, guards, retries, tracing) |
| `agentflow/agent.py` | Tools + planners + `HarnessAgent` loop |
| `agentflow/agents.py` | Code-gen `Agent` / `EchoAgent` / `LLMAgent` / `Verifier` |
| `agentflow/orchestrator.py` | Code-gen flow + DAG runner |
| `agentflow/steptypes.py` | Real step types: `shell` / `http` / `check` / `set` / `webhook` / `noop` |
| `agentflow/runbook.py` | Runbook format → compiles to Spec + real process registry |
| `agentflow/runstore.py` | SQLite audit trail (persist + query runs/steps) |
| `agentflow/runner.py` | `RunbookRunner`: execute via harness, persist each step |
| `agentflow/dashboard.py` | HTML run-history dashboard + live server / JSON API + `/admin` |
| `agentflow/admin/` | Unified action registry (handlers, executor, admin UI) |
| `agentflow/config.py` | `agentflow.toml` loading, `.env` bootstrap, project root discovery |
| `agentflow/nsv.py` | Modular NSV primitives + composable compounds (typed I/O ports, compatibility, definition loader, derive-from-spec, reference export, code-pattern scaffold) |
| `specs/life_framework_nsv.toml` | Derived NSV definitions for every node in the bundled spec (384 composites + 340 primitives) |
| `agentflow/cli.py` | `parse`/`list`/`lint`/`export`/`scaffold`/`harness`/`agent`/`run`/`runbook`/`runs`/`dashboard`/`admin`/`nsv`/`env` |
| `specs/life_framework.txt` | Source notes used in the demo |
| `agentflow/spec_toml.py` | TOML interchange for harness/agent specs |
| `examples/*.json` | Example runbooks (JSON) |
| `tests/` | 76 tests across parser, analysis, exporters, scaffold, harness, agent, steptypes, runbook, dashboard, env |

## Two layers, on purpose

- **Code-gen layer** (`orchestrator.py` + `agents.py`): an agent *writes code* for
  each component, gated by a `Verifier`. Use it to bootstrap a codebase.
- **Runtime layer** (`harness.py` + `agent.py`): the generated/registered process
  functions are *executed* against a shared context. Use it to actually run the
  framework's actions and to let an agent pursue goals over them.

## Tests

```bash
python -m pytest -q     # 76 passed
```

## Design notes / limitations

- The parser is heuristic — it recovers *structure*, not meaning. Generic node
  names (`PROCESS_X_VERIFY_28`) should be renamed to real domain concepts.
- Generated processes are runnable stubs (they record execution and check
  dependencies); fill in real behavior in the scaffolded package or by overriding
  registry entries.
- The bundled spec has 3 real dependency cycles, so `harness --dag` refuses to run
  until they're resolved (run `lint` to see them); flow execution still works.
