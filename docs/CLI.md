# agentflow CLI command book

A task-oriented reference for every `agentflow` command, each paired with its
**real outcome** (captured from an actual run, lightly trimmed where noted).

## Conventions

- Invoke the CLI as `python3 -m agentflow <command>` (the installed `agentflow`
  console script lands in `~/.local/bin`, which is not always on `PATH`).
- Commands read project defaults (store path, dashboard host/port, runbooks)
  from `agentflow.toml` in the project root.
- Execution commands accept `-v` / `-vv` for more detail and `-q` for less.
- Exit codes: `0` success, `1` usage/blocking error, `2` the run completed but
  did not pass (e.g. a failed step or unmet goal).

### Quick reference

| Command | Purpose |
| --- | --- |
| `setup` | One-time bootstrap: dirs, seed runbooks, write `dashboard.html` |
| `welcome` | **New users:** guided tour (`hello.af` → deploy → ledger) |
| `env` | Show integration env vars (masked) and their source |
| `parse` | Parse notes → structured spec (TOML) |
| `list` | List components and flows |
| `lint` | Analyze a spec: cycles, orphans, undefined refs, stats |
| `typecheck` | Compile-time `.af` gate validation (refs, produces, flow order) |
| `emit` | Emit `.af` from structured input with typecheck repair |
| `export` | Export spec as `agents-md` / `markdown` / `mermaid` |
| `scaffold` | Generate one editable process function per stage/action |
| `harness` | Execute process functions over a flow or the dependency DAG |
| `agent` | Plan a goal into actions and drive the harness |
| `run` | Code-gen layer: write+verify code per component with gates |
| `runbook` | Execute a real runbook (shell/http/check/webhook) and persist it |
| `runs` | Query the audit trail; verify a run's tamper-evident hash chain |
| `resume` | Resume a harness run paused for human approval |
| `anchor` | Anchor a run's chain head to a file or HTTP endpoint |
| `dashboard` | Render run history as HTML (static file or live server) |
| `admin` | List/run any registered action (parity with the `/admin` UI) |

```text
$ python3 -m agentflow --help
usage: agentflow [-h]
                 {setup,env,parse,list,lint,typecheck,emit,export,scaffold,harness,agent,runbook,runs,resume,anchor,dashboard,admin,run}
                 ...
```

---

## Spec pipeline

### `parse` — notes → structured spec

Turn loose architecture notes (or an existing `.toml`) into a machine-readable
spec. Writes TOML with `-o`, else prints to stdout.

```text
$ python3 -m agentflow parse specs/life_framework.txt -o spec.toml
Wrote 384 components and 486 flows to spec.toml
```

### `list` — components and flows

```text
$ python3 -m agentflow list specs/life_framework.txt
# 384 components, 486 flows

## Components
  [access] ACCESS_CONTROL
  [alert]  ALERT_SYSTEM_STATUS <- CHAIN_SECURITY_CHECK
  [buffer] BUFFER_VERIFY_SEQUENCE <- BEGIN_GATEWAY_ZERO_TRANSFER, KEY_UNIFORM_VERIFY_642, ERROR_DETECT_INITIAL
  ... (384 components)

## Flows
  flow_001: INITIALIZATION -> MEMORY
  ... (486 flows)
```

### `lint` — cycles, orphans, undefined refs, stats

Use `--strict` to exit non-zero when blocking issues (cycles) exist; `--json`
for machine output.

```text
$ python3 -m agentflow lint specs/life_framework.txt
Components: 384   Flows: 486

Components by kind:
  access: 13
  buffer: 17
  chain: 17
  ... (truncated)

Cycles: 3
  ! BUFFER_VERIFY_SEQUENCE -> KEY_UNIFORM_VERIFY_642
  ! BUFFER_TRANSFER_ARRAY -> HASH_DUMP_EXECUTE_ROUTE
  ! BUFFER_ZONE_PROTOCOL -> CIPHER_ZERO_WAIT_KEY
Orphan components (no dependency edges): 197
Components with undefined dependencies: 0
```

### `export` — agent context / docs / diagrams

`-f agents-md` (default) writes agent-ready context, `markdown` a human doc, and
`mermaid` a diagram (`--graph deps|flows`, `--max-edges N`).

````text
$ python3 -m agentflow export specs/life_framework.txt -f mermaid --graph deps --max-edges 6
```mermaid
flowchart LR
    BUFFER_VERIFY_SEQUENCE["BUFFER_VERIFY_SEQUENCE"]
    KEY_UNIFORM_VERIFY_642["KEY_UNIFORM_VERIFY_642"]
    BUFFER_VERIFY_SEQUENCE --> KEY_UNIFORM_VERIFY_642
    ...
    %% truncated to 6 edges
```
````

### `scaffold` — one process function per action

Writes an editable package (one module per `kind`) exposing a `REGISTRY` you can
load back into a `Harness`.

```text
$ python3 -m agentflow scaffold specs/life_framework.txt -o generated
Generated 565 process functions (666 action names) across 226 modules.
Package: generated/processes
Files written: 227
```

---

## Execution

### `harness` — run process functions over a flow or DAG

`--flow <name>` runs one flow; `--dag` runs every component in dependency order
(refuses to run if the graph has cycles). `--trace` prints the run timeline.

```text
$ python3 -m agentflow harness specs/life_framework.txt --flow flow_158
flow_158: 4 passed, 0 failed, 0 skipped
  [ok] 1/4 INIT x1      {"action":"INIT","kind":"init","depends_on":[]}
  [ok] 2/4 SECURITY x1  {"action":"SECURITY","kind":"security","depends_on":[]}
  [ok] 3/4 MEMORY x1    {"action":"MEMORY","kind":"memory","depends_on":[]}
  [ok] 4/4 PROCESS x1   {"action":"PROCESS","kind":"process","depends_on":[]}
```

### `agent` — plan a goal, then drive the harness

Picks a plan (`--planner flow|dag`), executes it, and re-plans on failure
(`--max-replans`). Exit code `2` if the goal is not achieved.

```text
$ python3 -m agentflow agent specs/life_framework.txt --goal "scan analyze and report security"
Goal: scan analyze and report security
Plan: SCAN -> ANALYZE -> REPORT -> ADJUST
goal ACHIEVED: 4 passed, 0 failed, 0 skipped (replans=0)
  [ok] 1/4 SCAN x1     {"action":"SCAN","kind":"scan","depends_on":[]}
  [ok] 2/4 ANALYZE x1  {"action":"ANALYZE","kind":"analyze","depends_on":[]}
  [ok] 3/4 REPORT x1   {"action":"REPORT","kind":"report","depends_on":[]}
  [ok] 4/4 ADJUST x1   {"action":"ADJUST","kind":"adjust","depends_on":[]}
```

### `run` — code-gen layer (write + verify code per component)

An agent writes code for each stage and a `Verifier` gates it (retry on failure).
`--flow`, `--all`, or `--dag`; `--report PATH` writes a JSON report.

```text
$ python3 -m agentflow run specs/life_framework.txt --flow flow_158
flow_158: 4 passed, 0 failed, 0 skipped
  [ok] INIT x1      (all checks passed)
  [ok] SECURITY x1  (all checks passed)
  [ok] MEMORY x1    (all checks passed)
  [ok] PROCESS x1   (all checks passed)
```

---

## Runbooks & the tamper-evident audit ledger

### `runbook` — execute real steps and persist the run

Runs typed `shell` / `http` / `check` / `set` / `webhook` / `noop` steps from a
local path or HTTP(S) URL (or `--name` / `--live` from `agentflow.toml`). Every
step is persisted to the audit ledger. `--validate-only` checks without running;
`--export PATH` writes a compliance report.

```text
$ python3 -m agentflow runbook examples/deploy_runbook.json --goal "v1.4.2 deploy"
Runbook: deploy_service (6 steps)
Goal:    v1.4.2 deploy
Source:  examples/deploy_runbook.json

run 2f56658f751c [passed]: 6 passed, 0 failed, 0 skipped
  [ok] 1/6 set_version (set) x1    0.0s     version=1.4.2
  [ok] 2/6 run_tests (shell) x1    0.0006s  exit=0
  [ok] 3/6 tests_passed (check) x1 0.0s     checked=1
  [ok] 4/6 build (shell) x1        0.0005s  exit=0
  [ok] 5/6 deploy (shell) x1       0.0004s  exit=0
  [ok] 6/6 health (check) x1       0.0s     checked=2

Persisted to data/runs.db as run 2f56658f751c
```

```text
$ python3 -m agentflow runbook examples/incident_runbook.json --validate-only
OK: incident_response (8 steps)
```

### `runs` — query the audit trail & verify integrity

List runs, inspect one by `--id`, show `--stats`, `--export` a report, or
`--verify` the tamper-evident hash chain.

```text
$ python3 -m agentflow runs
2f56658f751c  passed    deploy_service            0.0092s
```

```text
$ python3 -m agentflow runs --id 2f56658f751c --verify
VERIFIED  run 2f56658f751c  (6 steps)
  sealed head: 256fe3ee914bd3dcc846c84e630ac7c703fc707b1cab857162b666da724613c6
```

If the audit trail is altered after the fact, verification fails and names the
exact step (exit code `1`):

```text
$ python3 -m agentflow runs --id 2f56658f751c --verify   # after a row was edited in SQLite
TAMPERED  run 2f56658f751c: step 4 contents were altered after recording
  first broken step: seq 4
```

```text
$ python3 -m agentflow runs --stats
{
  "total_runs": 1,
  "by_status": { "passed": 1 },
  "flaky_actions": []
}
```

### `dashboard` — render run history

Write a static HTML file with `-o`, or serve a live governance console with
`--serve` (`--host`, `--port`). The live server re-reads the store each request.

```text
$ python3 -m agentflow dashboard -o dashboard.html
Wrote dashboard to dashboard.html
```

> Security note: the live server (`--serve`) currently exposes an unauthenticated
> admin API and defaults to host `0.0.0.0`. Until that is locked down, bind it to
> `127.0.0.1` (`--host 127.0.0.1`) and do not expose it on an untrusted network.

---

## Platform

### `setup` — one-time bootstrap

Creates store/dashboard dirs, seeds the configured runbooks into the store, and
writes `dashboard.html`. Reads `agentflow.toml`.

```text
$ python3 -m agentflow setup
Seeding runbooks from /workspace/agentflow.toml...
  [passed] deploy -> <run id>
  [passed] incident -> <run id>
...
agentflow is configured.
```

### `env` — integration environment

Shows masked values and where each came from (shell, `.env`, or `agentflow.toml
[env]`).

```text
$ python3 -m agentflow env
project root  /workspace
.env file     missing (/workspace/.env)
config        /workspace/agentflow.toml

  SLACK_WEBHOOK_URL            (not set)   [unset]
  HEALTH_CHECK_URL             (not set)   [unset]  (suggested: http://127.0.0.1:8000/api/runs when dashboard is running)
  AGENTFLOW_STORE              (not set)   [unset]
  AGENTFLOW_DASHBOARD_HOST     (not set)   [unset]
  AGENTFLOW_DASHBOARD_PORT     (not set)   [unset]
```

### `admin` — unified action control plane

Every user-facing operation is a registered action runnable from the CLI or the
`/admin` UI. `admin list` (optionally `--domain`, `--json`), `admin domains`, and
`admin run <action> --param k=v` (or `--params '<json>'`).

```text
$ python3 -m agentflow admin domains
agent
config
dashboard
env
harness
orchestrator
runbook
runs
setup
spec
```

```text
$ python3 -m agentflow admin list
# 24 admin actions

## agent
  agent.achieve          Plan and achieve a natural-language goal
    params: input, goal
## config
  config.show            Show project configuration
    params: —
... (24 actions across 10 domains)
```

```text
$ python3 -m agentflow admin run runs.verify --param id=2f56658f751c --json
{
  "ok": true,
  "action": "runs.verify",
  "output": {
    "run_id": "2f56658f751c",
    "ok": true,
    "steps": 6,
    "head": "256fe3ee914bd3dcc846c84e630ac7c703fc707b1cab857162b666da724613c6",
    "sealed_head": "256fe3ee914bd3dcc846c84e630ac7c703fc707b1cab857162b666da724613c6",
    "broken_at": null,
    "reason": "intact"
  },
  "error": null,
  "duration_s": 0.0004,
  "exit_code": 0
}
```
