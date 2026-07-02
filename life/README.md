# Life Framework — Directing Semantic Definitions

This directory contains **properly constructed** `.af` programs derived from
`specs/life_framework.txt`. Each file is a *directing semantic definition*:
not just a name, but an enforceable contract (responsibility, produces, gate).

## Architecture

```text
life_framework.txt          Raw directing architecture (structure only)
        │
        ▼ parse (heuristic)
      Spec                    384 components, 486 flows — stubs
        │
        ▼ refine (this directory)
   life/*.af                  Standardized actions + composites
        │
        ▼ typecheck + compile
   Harness → RunStore         Enforced semantics + audit trail
```

## Layout

| Path | Role |
|------|------|
| `components/verbs.af` | Standardized verb actions: SCAN, ANALYZE, REPORT, ADJUST, INIT, SECURITY, MEMORY, PROCESS, … |
| `components/init_memory.af` | Named components from Initialization → Memory data-flow |
| `composites/security_scan.af` | SCAN → ANALYZE → REPORT → ADJUST |
| `composites/init_security_memory_process.af` | INIT → SECURITY → MEMORY → PROCESS |
| `composites/scan_detect_respond.af` | SCAN → DETECT → RESPOND → UPDATE |
| `composites/init_memory_flow.af` | BEGIN_GATEWAY → BUFFER_VERIFY → KEY_UNIFORM_VERIFY |
| `map/integrated_system.map` | Full 10-section integrated system map (checks, balances, relays) |
| `map/comprehensive_blueprint.map` | 24-section architecture blueprint with inline checks and sub-steps |
| `operational/init_framework.af` | §1 Initialization with real `life()` adapters (not echo stubs) |
| `operational/security_matrix.af` | §2 Security Matrix with promoted sub-step checkpoints |
| `operational/init_security.af` | Combined §1 → §2 operational flow |

## Maps and operational runs

```bash
agentflow life run life/operational/init_security.af --flow init_then_security_operational
agentflow life run life/operational/security_matrix.af --flow security_matrix_operational
```

## Run

```bash
python3 examples/run_life_af.py
python3 examples/run_life_af.py --flow security_scan
python3 examples/run_life_af.py --all
python3 examples/run_life_af.py --goal "scan analyze and report security"
```

## Section planner

`agentflow.life_planner.LifeSectionPlanner` maps goals to composites by
life-framework **section** (initialization, security, memory, incident) instead
of bare token overlap.

See [`docs/LIFE_FRAMEWORK.md`](../docs/LIFE_FRAMEWORK.md) for the full mapping.
