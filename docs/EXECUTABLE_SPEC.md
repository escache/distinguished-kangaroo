# Executable specification

AgentFlow treats architecture maps as **source code**, not documentation. Trees and
arrow diagrams compile into a **knowledge graph** the runtime executes.

## The shift

| Before | After |
| --- | --- |
| `PROCESS_WAIT_BUFFER_ECHO ↓ Verification Relay` | Typed `ExecutionNode` with policies, relays, recovery |
| Hierarchy folders | Knowledge graph nodes + semantic edges |
| `[Check]` / `[Balance]` labels | Policies + consensus rules |
| Echo shell stubs | Verification relay pipeline + event stream |

## Pipeline

```
Human specification (.graph.yaml / .json / .toml)
        │
        ▼
Graph parser → ExecutionGraph
        │
        ▼
Graph compiler → Spec + ProcessRegistry + relay expansion
        │
        ▼
GraphExecutor → Harness + node lifecycle events
        │
        ▼
Audit ledger (RunStore hash chain)
```

## Node schema

Every tree entry becomes an executable node:

```yaml
process:
  id: PROCESS_WAIT_BUFFER_ECHO
  phase: Process
  requires:
    - BUFFER_VERIFY_SEQUENCE
    - KEY_UNIFORM_VERIFY_642
  requires_policies:
    - GatewayIntegrity
    - BufferIntegrity
    - KeyUniformity
  executes:
    - wait
    - echo
  verifies:
    - checksum
    - state
    - timeout
  outputs:
    - PROCESS_READY
  on_failure:
    retry: 3
    rollback: BUFFER_VERIFY_SEQUENCE
    escalate: ERROR_STATE_HANDLER
  audit:
    hash: true
    timestamp: true
    signature: true
  consensus:
    operator: AND
    conditions:
      - "Memory Stable"
      - "Gateway Alive"
```

## Typed edges

Arrows carry meaning:

```yaml
edges:
  - from: KEY_UNIFORM_VERIFY_642
    to: BUFFER_VERIFY_SEQUENCE
    relation: provides_key
  - from: BUFFER_VERIFY_SEQUENCE
    to: PROCESS_WAIT_BUFFER_ECHO
    relation: provides_buffer
```

## Policies (checks)

```yaml
policies:
  GatewayIntegrity:
    conditions:
      - "BEGIN_GATEWAY_ZERO_TRANSFER.state == READY"
  BufferIntegrity:
    conditions:
      - "exists BUFFER_VERIFY_SEQUENCE"
```

Nodes reference policies via `requires_policies`. The compiler turns conditions
into runtime gates.

## Balance → consensus

```yaml
consensus:
  require_verifiers: 2
  total_verifiers: 3
  operator: AND
  conditions:
    - "Hash == Expected"
    - "Memory Stable"
```

## Verification relay pipeline

Every node is expanded into an automatic pipeline:

1. structural
2. dependency
3. policy
4. **execute** (verbs: wait, echo, …)
5. output
6. audit (hash + timestamp)
7. state
8. signature
9. consensus

Stages become harness components: `{NODE}__relay_{stage}` and `{NODE}__execute`.

## Node lifecycle events

Nothing runs silently. The executor emits:

| Event | Meaning |
| --- | --- |
| `node_started` | Node entered |
| `node_validated` | Preconditions satisfied |
| `node_executing` | Verbs running |
| `node_verified` | Gates passed |
| `node_completed` | Node finished |
| `node_failed` | Failure |
| `node_recovered` | Retry succeeded |
| `node_rolled_back` | Rollback target invoked |
| `node_consensus_reached` | Balance/consensus satisfied |
| `relay_stage` | Verification relay step |

Events feed the tracer and audit ledger.

## CLI

```bash
# Validate a graph spec
python3 -m agentflow graph validate life/spec/process_wait_buffer_echo.graph.yaml

# Compile + execute
python3 -m agentflow graph run life/spec/minimal.graph.json -v

# JSON report
python3 -m agentflow graph run life/spec/minimal.graph.json --report /tmp/graph.json
```

Formats: `.graph.json`, `.graph.toml` (stdlib), `.graph.yaml` (requires `pyyaml`).

## Example specs

| File | Description |
| --- | --- |
| `life/spec/process_wait_buffer_echo.graph.yaml` | Full PROCESS_WAIT_BUFFER_ECHO chain |
| `life/spec/minimal.graph.json` | Two-node test chain |

## Python API

```python
from agentflow.graph_parser import parse_graph_file
from agentflow.graph_compile import compile_graph, GraphExecutor

graph = parse_graph_file("life/spec/minimal.graph.json")
bundle = compile_graph(graph)
result = GraphExecutor(bundle).run()
print(result["summary"], result["events"])
```

## Module packages (roadmap)

Category trees map to framework packages:

```
agentflow/initialization/
agentflow/memory/
agentflow/process/
agentflow/verification/
agentflow/recovery/
...
```

Each package will own node type implementations; graph specs reference them by
`category` and `executes` verbs.

## Relation to `.af` and life maps

| Format | Role |
| --- | --- |
| `.map` | Human architecture tree (import) |
| `.graph.yaml` | **Executable specification** (nodes, edges, policies) |
| `.af` | Compiled action graphs for harness |
| TOML spec | IR for persistence |

Roadmap: `graph compile → .af` and `map import → graph` in one pipeline.

## See also

- [EXECUTION_ARCHITECTURE.md](EXECUTION_ARCHITECTURE.md) — complete execution model (governance, lifecycle, recovery, audit)
- [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) — system architecture
- [LIFE_FRAMEWORK.md](LIFE_FRAMEWORK.md) — life maps and operational adapters
- `agentflow/graph_schema.py` — datamodel source of truth
