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

The **integrated system map** is the life-framework authoring format for full
directing definitions with explicit relay semantics. Maps use tree notation:

```text
├── BUFFER_VERIFY_SEQUENCE (Line 4)
│   └── [Verification Relay] Relay check of sequence buffer integrity
```

### Relay kinds

| Relay in map | `.af` `relay:` | Gate pattern |
|--------------|----------------|--------------|
| `[Check]` | `check` | `exit == 0` + stdout contains component tag |
| `[Balance]` | `balance` | `depends_on` prev + `exit == prev.exit` |
| `[Verification]` | `verification` | `exists` prev + `exists` self |
| `[Verification Relay]` | `verification_relay` | same as verification |

End-to-end integration chains (section 10) become `flow` blocks, e.g.
`KEY_UNIFORM_VERIFY_642 → BUFFER_VERIFY_SEQUENCE → PROCESS_WAIT_BUFFER_ECHO`.

### Compile and run

```bash
# Map → directing .af
agentflow life compile life/map/integrated_system.map \
  -o life/generated/integrated_system.af

# Typecheck + run an integration flow
agentflow typecheck life/generated/integrated_system.af
agentflow life run life/map/integrated_system.map \
  --flow flow_key_uniform_verify_642_buffer_verify_sequence_pr
```

Source map: [`life/map/integrated_system.map`](../life/map/integrated_system.map)  
Generated: [`life/generated/integrated_system.af`](../life/generated/integrated_system.af)

## Migration roadmap

1. ✅ Canonical verb composites (`life/composites/`)
2. ✅ Named init/memory components (`life/components/init_memory.af`)
3. ✅ Integrated system map → `.af` (`agentflow life compile`)
4. ⬜ Auto-extract remaining verb chains from `life_framework.txt` → `.af`
5. ⬜ Promote top 50 named components from stubs to `.af`
6. ⬜ Unify bare verbs (`SCAN`) and UPPER_SNAKE names in one catalog
7. ⬜ Replace heuristic `.txt` import with `.af` as primary authoring format

## Related

- [`life/README.md`](../life/README.md) — run commands
- [`docs/LANGUAGE.md`](LANGUAGE.md) — `.af` language reference
- [`examples/run_life_framework.py`](../examples/run_life_framework.py) — legacy `.txt` demo
- [`examples/run_life_af.py`](../examples/run_life_af.py) — semantic `.af` demo
