# AgentFlow

A governance-first agentic harness: you declare components, flows and gates in a
small language, the harness executes them under a policy, and every step lands in
a tamper-evident SQLite ledger that a dashboard reads.

> **This copy is reference-only.** `MIGRATED.md` states that AgentFlow now lives at
> [escache/agentflow](https://github.com/escache/agentflow) and that
> `distinguished-kangaroo` is retained for archived crypto-research branches.
> `.github/workflows/sync-to-agentflow.yml` force-pushes `main` downstream on every
> push. Clone the canonical repo for active development; read this page to
> understand the copy embedded here.

## The model

```
notes (.txt) ─┐
.af programs ─┼─► Spec (components + flows) ─► ProcessRegistry + gate guard
runbook JSON ─┤                                        │
life .map     ─┘                                       ▼
                    Policy ──► Harness ──► RunStore (hash-chained SQLite)
                                                       │
                                            Dashboard / Admin console
```

| Concept | Definition | Code |
| --- | --- | --- |
| **Spec** | Named `Component`s plus ordered `Flow`s | `agentflow/schema.py` |
| **Flow** | An ordered pipeline of stage names | `Flow.stages` |
| **Harness** | The runtime: policy → process function → gate → retry → trace | `agentflow/harness.py` |
| **Runbook** | An ops recipe of typed steps (`shell`, `http`, `check`, `set`, `noop`, `webhook`) | `agentflow/runbook.py`, `steptypes.py` |
| **NSV** | Node State Variable — a typed primitive or a compound chain with port compatibility | `agentflow/nsv.py` |
| **Gate** | A postcondition checked after each action; all gates AND together | `agentflow/af_gates.py` |
| **Policy** | Pre-action allow/deny over shell patterns, step types and required gates | `agentflow/policy.py`, `examples/policies/default.toml` |
| **Audit ledger** | Every run and step, hash-chained | `agentflow/runstore.py` → `data/runs.db` |
| **Dashboard** | Static HTML or a live server over the ledger | `agentflow/dashboard.py` |
| **Admin plane** | Programmatic parity with the dashboard | `agentflow/admin/` |

Policy runs **before** an action, gates run **after**. That split is the whole
governance story.

There are two execution modes. The **orchestrator** (`agentflow run`) has agents
generate code per component and a `Verifier` check contracts between stages. The
**harness** (`agentflow harness`, `runbook`, `.af`) executes registered process
functions. Only the harness path is what most of the repo exercises.

## The `.af` language

Parser in `agentflow/af_parser.py`, AST in `af_ast.py`, spec in `docs/LANGUAGE.md`.

```af
component run_tests {
  responsibility: "run the unit suite"
  depends_on: build
  do: shell("pytest -q")
  produces: exit, stdout
  policy: production
  gate: exit == 0
}

flow deploy(version: string = "1.4.2") {
  set_version -> run_tests -> deploy
}
```

Compilation pipeline:

```
.af → af_parser.parse_file() → AfProgram
    → af_typecheck.typecheck_program()      # refs and gates validated at compile time
    → af_compile.compile_program()          # Spec + ProcessRegistry + guard
    → Spec.to_toml()
```

Gate forms: comparisons (`exit == 0`, `run_tests.exit == 0`), `exists ref`, and
`ref contains "text"`.

## The audit ledger

`data/runs.db`, overridable via `agentflow.toml` `[store] path` or the
`AGENTFLOW_STORE` environment variable.

| Table | Contents |
| --- | --- |
| `runs` | Run id, runbook, goal, status, timestamps, `chain_head`, `source_hash` |
| `steps` | Per-step action, type, status, attempts, I/O, `prev_hash`, `hash` |
| `policy_decisions` | The pre-action verdict for each step |
| `run_checkpoints` | Human-in-the-loop pause and resume state |
| `approvals` | Pending and granted approval tokens |

Each step hash is `SHA256(prev_hash + "\n" + canonical_json_payload)`, with a
genesis of 64 zeros, and `runs.chain_head` seals the latest link. Tampering,
reordering or deleting a step breaks verification:

```bash
python3 -m agentflow runs --id <run_id> --verify
```

`agentflow/evidence.py` exports signed zip bundles; `anchor.py` anchors a chain
head externally.

## Dashboard and admin

```bash
python3 -m agentflow dashboard --serve --host 0.0.0.0 --port 8000
python3 -m agentflow dashboard -o dashboard.html      # static snapshot
```

| Route | Purpose |
| --- | --- |
| `/` | The HTML dashboard, self-refreshing when served live |
| `/admin` | Admin console UI |
| `/api/runs`, `/api` | `{stats, runs}` JSON |
| `/api/runbooks`, `/api/runbooks/<name>` | Configured runbook manifest and body |
| `/api/admin/actions` | Action catalog |
| `/api/admin/execute` | `POST {action, params}` |

The live server builds a fresh `RunStore` per request, so new runs appear on
refresh without a restart. With `[auth] require = true` and `api_keys` set, admin
routes need `Authorization: Bearer …` or `X-AgentFlow-Key`.

## CLI

```
setup | welcome | env | parse | list | lint | typecheck |
life {compile, run} | graph {validate, run} | emit | resume | anchor |
export | scaffold | harness | agent | runbook | runs | dashboard |
admin {list, domains, run} | nsv {derive, list, validate, show, export, scaffold, run} | run
```

```bash
python3 -m agentflow setup                       # dirs, seeded runbooks, dashboard.html
python3 -m agentflow welcome                     # guided first run
python3 -m agentflow lint specs/life_framework.txt
python3 -m agentflow typecheck examples/deploy.af
python3 -m agentflow harness examples/deploy.af --param version=1.4.2 --trace
python3 -m agentflow runbook examples/deploy_runbook.json --goal "ship 1.4.2"
python3 -m agentflow runbook --name incident --goal "SEV2 checkout-api"
python3 -m agentflow runs --stats
python3 -m agentflow runs --id <id> --export evidence.zip --bundle
python3 -m agentflow nsv run examples/nsv_definitions.toml BEGIN_GATEWAY_ZERO_TRANSFER --trace
python3 -m agentflow life run life/operational/init_security.af --flow init_then_security_operational
```

Exit codes: `0` success, `1` usage or verification failure, `2` the run completed
but failed a gate or goal, `3` pending human approval.

## Examples and specs

| Path | Demonstrates |
| --- | --- |
| `examples/hello.af` | Minimal two-step flow with an `exists` gate |
| `examples/deploy.af` | Six-stage parameterised deploy with cross-reference gates |
| `examples/deploy_fail.af` | An intentional gate failure |
| `examples/approve_deploy.af` | Human-in-the-loop approval and resume |
| `examples/common.af`, `import_demo.af` | Import merge semantics |
| `examples/deploy_runbook.json` | Deploy pipeline with offline-safe echoes |
| `examples/incident_runbook.json`, `production_incident_runbook.json` | SEV2 and SEV1 flows, the latter with `webhook` and `http` steps |
| `examples/nsv_definitions.toml` | Primitive and compound NSV catalog |
| `examples/policies/default.toml` | The default production policy |
| `examples/governance_demo.sh` | End-to-end: deploy, typecheck, fail, verify, anchor, evidence, emit |
| `specs/life_framework.txt` | ~1800 lines of architecture notes that parse to 384 components and 486 flows |

## The life framework

`specs/life_framework.txt` parses into structure with stub semantics. `life/`
holds the curated version with real behaviour:

| Path | Contents |
| --- | --- |
| `life/components/` | Standard verbs (SCAN, ANALYZE, INIT, …) and init/memory components |
| `life/composites/` | Canonical flows such as `security_scan`, `init_security_memory_process` |
| `life/operational/` | Programs wired to real `life()` adapters rather than echo stubs |
| `life/map/` | `.map` files compiled to `.af` by `agentflow life compile` |
| `life/spec/` | Executable graph specs for the graph subsystem (needs the `graph` extra) |

`agentflow/life_planner.py` maps a goal to a section (initialization, security,
memory, incident) and picks the canonical composite flow.

## Configuration

`agentflow.toml` sets `[store] path`, `[dashboard]` title/host/port/html,
`[policy] path`, `[auth] require`, the named `[runbooks]`, the default `[spec]`,
and `[setup]` behaviour. `Makefile` wraps the common targets (`install`, `setup`,
`dashboard`, `demo`, `run`, `report`, `test`, `docs`, `docs-serve`).

## Documentation

`docs/` is almost entirely AgentFlow and is what `.github/workflows/docs.yml`
builds:

| Doc | Contents |
| --- | --- |
| `index.md` | MkDocs landing page |
| `NEW_USER.md` | Five-minute onboarding |
| `TECHNICAL_GUIDE.md` | The canonical deep reference |
| `FRAMEWORK.md` | Positioning against LangGraph and CrewAI |
| `LANGUAGE.md` | The `.af` v1 specification |
| `LIFE_FRAMEWORK.md` | Life sections mapped to AgentFlow layers |
| `EXECUTABLE_SPEC.md`, `EXECUTION_ARCHITECTURE.md` | Graph specs and the formal execution model |
| `CLI.md` | Task-oriented command book |
| `REPOSITORY.md`, `OWN_REPO.md`, `COPY_TO_AGENTFLOW.md` | Repository split and sync mechanics |

`docs/WEAK_ENTROPY_METHODS.md` is the odd one out — it belongs to the
[weak-entropy workstream](Weak-Entropy-Research.md).

## AgentFlow beyond the framework

Two C-Theory branches use AgentFlow as the driver for research pipelines rather
than as a product:
[the bitsavers research agent](Branch-cursor-bitsavers-ctheory-agent-bbc6.md)
registers literature-hunt runbooks, and
[the self-improvement work](https://github.com/escache/distinguished-kangaroo/pull/80)
chains backtest → validation → hunt simulation → export behind a pytest gate.
