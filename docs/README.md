# AgentFlow documentation

Professional technical reference for the governance-first agentic framework.

## Start here

| Audience | Document | What you get |
| --- | --- | --- |
| **Everyone** | [Technical Guide](TECHNICAL_GUIDE.md) | Full system architecture, runtime model, governance, and operations |
| **New users** | [New User Guide](NEW_USER.md) | Five-minute install → first governed run |
| **Language authors** | [`.af` Language Reference](LANGUAGE.md) | Syntax, typecheck rules, stdlib, compilation model |
| **Life framework** | [Life Framework](LIFE_FRAMEWORK.md) | Maps, composites, operational adapters, migration roadmap |
| **CLI operators** | [CLI Command Book](CLI.md) | Every command with captured outcomes |
| **Product / positioning** | [Framework Overview](FRAMEWORK.md) | Problem statement, differentiation, roadmap |

## Documentation map

```
                    ┌─────────────────────┐
                    │  TECHNICAL_GUIDE    │  ← canonical reference
                    └──────────┬──────────┘
           ┌───────────────────┼───────────────────┐
           ▼                   ▼                   ▼
    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
    │  LANGUAGE   │    │ LIFE_FRAME  │    │    CLI      │
    │  (.af v1)   │    │  (maps/ops) │    │  (commands) │
    └─────────────┘    └─────────────┘    └─────────────┘
           │                   │                   │
           └───────────────────┴───────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │  Harness + Ledger   │
                    │  (single runtime)   │
                    └─────────────────────┘
```

## Quick paths

### Run your first governed pipeline

```bash
pip install -e ".[dev]"
python3 -m agentflow welcome
python3 -m agentflow harness examples/deploy.af --param version=1.4.2
```

### Author a verified action graph

1. Read [Language Reference](LANGUAGE.md) — components, gates, flows.
2. Write `.af` source under `examples/` or `life/`.
3. Validate: `python3 -m agentflow typecheck your_program.af`
4. Execute: `python3 -m agentflow harness your_program.af`

### Operate with audit trail

1. Configure `agentflow.toml` ([Technical Guide § Configuration](TECHNICAL_GUIDE.md#configuration)).
2. Run a runbook: `python3 -m agentflow runbook --name production --goal "SEV1"`
3. Inspect ledger: `python3 -m agentflow runs --limit 10`
4. Open dashboard: `python3 -m agentflow dashboard --serve`

### Life framework (architecture → execution)

1. [Life Framework](LIFE_FRAMEWORK.md) — three layers (action, composite, section).
2. Compile a map: `agentflow life compile life/map/comprehensive_blueprint.map -o out.af`
3. Operational runs: `agentflow life run life/operational/init_security.af --flow init_then_security_operational`

## Repository layout (documentation-related)

| Path | Contents |
| --- | --- |
| `docs/TECHNICAL_GUIDE.md` | System architecture and operations reference |
| `docs/LANGUAGE.md` | `.af` language specification (v1) |
| `docs/LIFE_FRAMEWORK.md` | Life maps, relays, operational adapters |
| `docs/CLI.md` | CLI command book |
| `docs/FRAMEWORK.md` | Positioning and product framing |
| `docs/NEW_USER.md` | Onboarding walkthrough |
| `examples/*.af` | Runnable language examples |
| `life/` | Life framework maps, composites, operational programs |
| `specs/life_framework.txt` | Legacy architecture notes (structure-only import) |

## Conventions

- **CLI invocation:** `python3 -m agentflow <command>` (preferred in docs and CI).
- **Exit codes:** `0` success · `1` usage or blocking error · `2` run completed but did not pass.
- **Configuration:** Project root `agentflow.toml`; secrets in `.env` (see `.env.example`).
- **Version:** Documentation reflects AgentFlow **v0.1.0** (Python ≥ 3.11).

## Contributing to docs

When changing runtime behavior, update in this order:

1. [Technical Guide](TECHNICAL_GUIDE.md) — architecture or behavior changes.
2. Specialized reference ([LANGUAGE.md](LANGUAGE.md), [CLI.md](CLI.md), [LIFE_FRAMEWORK.md](LIFE_FRAMEWORK.md)).
3. [README.md](../README.md) — only the quick-start summary if user-facing defaults change.
