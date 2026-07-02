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

## Migration roadmap

1. ✅ Canonical verb composites (`life/composites/`)
2. ✅ Named init/memory components (`life/components/init_memory.af`)
3. ⬜ Auto-extract remaining verb chains from `life_framework.txt` → `.af`
4. ⬜ Promote top 50 named components from stubs to `.af`
5. ⬜ Unify bare verbs (`SCAN`) and UPPER_SNAKE names in one catalog
6. ⬜ Replace heuristic `.txt` import with `.af` as primary authoring format

## Related

- [`life/README.md`](../life/README.md) — run commands
- [`docs/LANGUAGE.md`](LANGUAGE.md) — `.af` language reference
- [`examples/run_life_framework.py`](../examples/run_life_framework.py) — legacy `.txt` demo
- [`examples/run_life_af.py`](../examples/run_life_af.py) — semantic `.af` demo
