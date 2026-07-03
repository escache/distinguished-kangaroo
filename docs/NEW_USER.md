# New user guide

**Start here if you've never used AgentFlow.** This guide gets you from zero to a
governed, auditable pipeline in about five minutes — no API keys, no cloud, no
prior context required.

## What you're installing

AgentFlow is a **governance-first runtime** for autonomous systems:

- **`.af` programs** — small verified action graphs (components + gates + flows)
- **Harness** — executes every step, enforces gates, retries on failure
- **RunStore** — tamper-evident SQLite ledger of every run
- **Policy** — declarative allow/deny before dangerous actions run

> Models are pluggable. Policy, gates, and the ledger are not.

## Step 1 — Install

```bash
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
pip install -e ".[dev]"
```

Or use the helper script:

```bash
bash scripts/new_user.sh
```

## Step 2 — First-run tour

```bash
python3 -m agentflow welcome
```

This command walks you through:

1. **Hello world** — `examples/hello.af` (2 components, 1 gate)
2. **Typecheck** — compile-time validation of gate refs
3. **Deploy pipeline** — `examples/deploy.af` (6 stages, policy + gates)
4. **Intentional failure** — `examples/deploy_fail.af` (see gates block bad state)
5. **Audit ledger** — list runs, verify hash chain
6. **Evidence export** — zip bundle for compliance

Exit code `0` means the tour completed successfully.

## Step 3 — Your first program

Create `my_pipeline.af`:

```af
flow release {
  build -> ship
}

component build {
  responsibility: "Build the artifact"
  do: shell("echo building && true")
  produces: exit, stdout, stderr
  gate: build.exit == 0
}

component ship {
  responsibility: "Ship only if build succeeded"
  depends_on: build
  gate: build.exit == 0
  gate: build.stdout contains "building"
}
```

Validate and run:

```bash
python3 -m agentflow typecheck my_pipeline.af
python3 -m agentflow harness my_pipeline.af
python3 -m agentflow runs --limit 3
```

## Step 4 — Understand the output

After `harness`, you'll see something like:

```text
deploy: 6 passed, 0 failed, 0 skipped
  [ok] 1/6 set_version x1  {'version': '1.4.2'}
  [ok] 2/6 run_tests x1  exit=0
  ...
  persisted: data/runs.db (run_id=abc123)
```

| Symbol | Meaning |
| --- | --- |
| `[ok]` | Step passed (process + gates) |
| `[XX]` | Step failed (gate or process error) |
| `[--]` | Skipped (upstream failure) |
| `x1` | Attempts used |

Verify the ledger was not tampered with:

```bash
python3 -m agentflow runs --id <run_id> --verify
```

## Step 5 — Governance features (optional)

### Human approval (HITL)

```bash
python3 -m agentflow harness examples/approve_deploy.af
# Run pauses — note the run_id
python3 -m agentflow resume <run_id> --by your-name
```

### Policy

Policy rules live in `examples/policies/default.toml`. Components tagged
`policy: production` only run when the active policy environment matches.

### Evidence bundle

```bash
python3 -m agentflow runs --id <run_id> --export evidence.zip --bundle
```

### External anchor

```bash
python3 -m agentflow anchor <run_id> /tmp/anchor.json
```

## Step 6 — Where to go next

| Goal | Doc / command |
| --- | --- |
| Language reference | [`docs/LANGUAGE.md`](LANGUAGE.md) |
| CLI command book | [`docs/CLI.md`](CLI.md) |
| Architecture & positioning | [`docs/FRAMEWORK.md`](FRAMEWORK.md) |
| Full governance demo | `bash examples/governance_demo.sh` |
| Autonomous dev agent patterns | `examples/autonomous_dev_agent.py --once` |
| Live dashboard | `python3 -m agentflow dashboard --serve` |

## Mental model (30 seconds)

```text
.af source  →  typecheck  →  harness  →  RunStore  →  evidence
                  ↑              ↑
            catches bad      enforces gates
            gate refs        + policy per step
```

Every action declares **what it does**, **what it produces**, and **how it's
verified**. The runtime enforces that contract — agents don't get to skip it.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `typecheck failed: unknown ref` | Add `produces:` on upstream components |
| `harness` exits `2` | A gate failed — read the `[XX]` line for the reason |
| `harness` exits `3` | Approval required — run `agentflow resume` |
| `No module named agentflow` | Run `pip install -e ".[dev]"` from repo root |
| Dashboard empty | Run `python3 -m agentflow setup` or any harness command first |

## One-liner cheat sheet

```bash
python3 -m agentflow welcome                              # new-user tour
python3 -m agentflow typecheck examples/hello.af        # compile check
python3 -m agentflow harness examples/hello.af           # execute
python3 -m agentflow runs --limit 5                      # audit trail
python3 -m agentflow runs --id RUN_ID --verify           # tamper check
python3 -m agentflow emit --goal "smoke" --stage a --stage b -o out.af
```

Welcome aboard.
