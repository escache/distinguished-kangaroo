# Life Framework → AgentFlow

The **life framework** (`specs/life_framework.txt`) is the directing architecture
this system is built on. AgentFlow exists to turn that architecture into
**standardized, enforceable semantic definitions**.

## Three layers

| Layer | Life framework | AgentFlow | Properly constructed? |
|-------|----------------|-----------|----------------------|
| **Action** | `BUFFER_VERIFY_SEQUENCE`, `SCAN` | `Component` | `.af` with `do` + `produces` + `gate` |
| **Composite** | `SCAN → ANALYZE → REPORT → ADJUST` | `Flow` | `.af` `flow` block importing verb components |
| **Section** | INITIALIZATION, SECURITY MATRIX, MEMORY | `LifeSectionPlanner` | Keyword → composite mapping |

## Directing semantic definition

A life-framework node becomes a **directing semantic definition** when it declares:

1. **responsibility** — functional meaning (not auto-humanized identifier)
2. **depends_on** — composite ordering / data-flow edges
3. **produces** — context schema exported to downstream gates
4. **gate** — runtime proof the action did its job

Example (`life/components/init_memory.af`):

```af
component BUFFER_VERIFY_SEQUENCE {
  responsibility: "Validate inbound buffer integrity before memory write"
  depends_on: BEGIN_GATEWAY_ZERO_TRANSFER
  do: shell("echo '[MEMORY] buffer verify sequence' && true")
  produces: exit, stdout, stderr
  gate: BUFFER_VERIFY_SEQUENCE.exit == 0
  gate: BUFFER_VERIFY_SEQUENCE.stdout contains "buffer verify"
}
```

## Canonical composites (authored)

| Composite | Verb chain | Life framework source |
|-----------|------------|----------------------|
| `security_scan` | SCAN → ANALYZE → REPORT → ADJUST | § SECURITY_SCAN maintenance |
| `init_security_memory_process` | INIT → SECURITY → MEMORY → PROCESS | § conceptual maintenance |
| `scan_detect_respond` | SCAN → DETECT → RESPOND → UPDATE | § incident response |
| `init_memory_flow` | BEGIN_GATEWAY → BUFFER_VERIFY → KEY_UNIFORM_VERIFY | § data-flow mapping §1 |

## Two paths into the runtime

| Input | Meaning depth | Use when |
|-------|---------------|----------|
| `specs/life_framework.txt` | Structure only (stubs) | Exploring scale, scaffold, AGENTS.md export |
| `life/**/*.af` | Full semantics | Production execution, governance, audit |

Both compile to the same harness runtime. Only `.af` gets compile-time typecheck
and real gates.

## Planner semantics

- **`FlowPlanner`** — token overlap between goal and flow stages
- **`LifeSectionPlanner`** — maps goal keywords to life-framework **sections**,
  then selects the canonical composite for that section

```python
from agentflow.life_planner import LifeSectionPlanner, life_section_for_goal

life_section_for_goal("scan analyze security")  # → "security"
```

## Integrated system map (checks, balances, verification relays)

The life framework supports **two map dialects** that compile to directing `.af`:

| Dialect | Source example | Check syntax |
|---------|----------------|--------------|
| **Integrated** | `life/map/integrated_system.map` | Relay line: `└── [Verification Relay] …` |
| **Blueprint** | `life/map/comprehensive_blueprint.map` | Inline: `[Check: Gateway Transfer Initiated?]` |

Blueprint maps also capture **implementation sub-steps** under each checkpoint;
these are embedded in the component `do` shell and responsibility chain.

### Relay kinds

| Relay in map | `.af` `relay:` | Gate pattern |
|--------------|----------------|--------------|
| `[Check]` / `[Check: …]` | `check` | `exit == 0` + stdout contains component tag |
| `[Balance]` / `[Balance: …]` | `balance` | `depends_on` prev + `exit == prev.exit` |
| `[Verification]` | `verification` | `exists` prev + `exists` self |
| `[Verification Relay]` | `verification_relay` | same as verification |

Hierarchy in blueprint maps becomes `depends_on` edges (parent checkpoint → child).

End-to-end integration chains become `flow` blocks — one per numbered section,
plus bootstrap paths across canonical init components.

### Compile and run

```bash
# Integrated map (59 components, 10 sections)
agentflow life compile life/map/integrated_system.map \
  -o /tmp/integrated_system.af

# Comprehensive blueprint (104 checkpoints, 24 sections)
agentflow life compile life/map/comprehensive_blueprint.map \
  -o /tmp/comprehensive_blueprint.af

agentflow typecheck /tmp/comprehensive_blueprint.af
agentflow life run life/map/comprehensive_blueprint.map \
  --flow flow_init_security_memory_bootstrap
```

Source maps:
- [`life/map/integrated_system.map`](../life/map/integrated_system.map)
- [`life/map/comprehensive_blueprint.map`](../life/map/comprehensive_blueprint.map)

## Operational adapters (§1 Initialization)

Maps compile to **directing definitions** (structure + gates). For **real execution**
of §1 Initialization, use operational adapters via `life("COMPONENT")` do blocks:

| Layer | What runs | Example |
|-------|-----------|---------|
| Directing | `shell("echo …")` stubs | `agentflow life compile …` |
| Operational | Python adapters (crypto, memory, gateway markers) | `life/operational/init_framework.af` |

```bash
agentflow life run life/operational/init_framework.af --flow init_framework_operational
agentflow life run life/operational/init_framework.af --flow init_bootstrap_operational
```

Operational §1 adapters perform real (local, self-contained) work:
- Gateway markers + connectivity probe
- `secrets` key material + SSL availability check
- SHA-256 hash verification
- Secure channel file with permissions
- Hash-chain integrity across nodes
- 256 KiB memory buffer pattern test
- Key echo + join-query consistency checks
- Secondary gateway failover marker

Workdir: `AGENTFLOW_LIFE_WORKDIR` (default `/tmp/agentflow-life`).

### §2 Security Matrix (operational)

Promoted sub-steps as first-class gated components (key generation → distribution → rotation, encrypt/decrypt, hash compute/verify).

```bash
# Full §1 → §2 chain (26 stages)
agentflow life run life/operational/init_security.af --flow init_then_security_operational

# §2 alone (requires §1 crypto in workdir)
agentflow life run life/operational/security_matrix.af --flow security_matrix_operational
```

## Migration roadmap

1. ✅ Canonical verb composites (`life/composites/`)
2. ✅ Named init/memory components (`life/components/init_memory.af`)
3. ✅ Integrated system map → `.af` (`agentflow life compile`)
4. ✅ §1 operational adapters (`life()` do + `life/operational/init_framework.af`)
5. ✅ §2 operational adapters with promoted sub-steps (`life/operational/security_matrix.af`)
6. ⬜ Operational adapters for §3–§24
7. ⬜ Auto-extract remaining verb chains from `life_framework.txt` → `.af`
8. ⬜ Promote top 50 named components from stubs to `.af`
9. ⬜ Unify bare verbs (`SCAN`) and UPPER_SNAKE names in one catalog
10. ⬜ Replace heuristic `.txt` import with `.af` as primary authoring format

## Related

- [`life/README.md`](../life/README.md) — run commands
- [`docs/LANGUAGE.md`](LANGUAGE.md) — `.af` language reference
- [`examples/run_life_framework.py`](../examples/run_life_framework.py) — legacy `.txt` demo
- [`examples/run_life_af.py`](../examples/run_life_af.py) — semantic `.af` demo
