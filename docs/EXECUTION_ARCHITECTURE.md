# AgentFlow Execution Architecture

Formal execution model: every node, edge, policy, verifier, recovery action, and
audit event is a **structured object with explicit semantics**. The framework
compiles declarative specifications into an executable graph.

For the v1 graph DSL, see [EXECUTABLE_SPEC.md](EXECUTABLE_SPEC.md).

---

## Vision

```
Human Specification
        │
        ▼
AgentFlow Execution Spec (.graph.yaml)
        │
        ▼
Semantic Validator
        │
        ▼
Dependency Graph Builder
        │
        ▼
Policy Engine
        │
        ▼
Verification Relay Generator
        │
        ▼
Execution Planner
        │
        ▼
Runtime Executor (Harness)
        │
        ▼
Event Stream + Lifecycle State Machine
        │
        ▼
Audit Ledger (hash chain)
        │
        ▼
Cryptographic Verification
```

AgentFlow is an **execution operating system**: primary input is specification,
primary output is verifiable execution trace.

---

## System layers

```
SYSTEM
│
├── GOVERNANCE LAYER
│      ├── Mission Definition
│      ├── Global Context
│      └── Execution Plan
│
├── KNOWLEDGE GRAPH
│      ├── NodeSpec (complete executable objects)
│      ├── GraphEdge (typed semantic edges)
│      ├── PolicySpec (first-class policies)
│      ├── CheckObject (executable checks)
│      └── BalanceObject (consensus)
│
├── COMPILATION
│      ├── Verification pipeline expansion
│      ├── Recovery wiring
│      └── Harness Spec + Registry
│
└── RUNTIME
       ├── GraphExecutor
       ├── Node lifecycle tracker
       ├── Event stream
       └── Audit ledger
```

Everything below inherits **governance**.

---

## Complete node object

A node is not a label — it is an executable object (`NodeSpec`):

| Field group | Fields |
| --- | --- |
| **Identity** | `id`, `name`, `description`, `category`, `phase`, `owner`, `version` |
| **I/O** | `inputs`, `outputs`, `requires`, `required_state`, `expected_state` |
| **Policy** | `requires_policies`, `security_policies`, `check_refs`, `balance_ref` |
| **Execution** | `executes`, `verifies`, `timeout_seconds`, `resource_requirements` |
| **Recovery** | `recovery.retry`, `recovery.rollback`, `recovery.escalation` |
| **Proof** | `success_criteria`, `failure_criteria`, `evidence_produced` |
| **Audit** | `audit.*` (hash, signature, ledger, compliance) |
| **Navigation** | `next_nodes`, `state_transitions`, `metrics` |

---

## Node lifecycle

Every node moves through explicit states (`NodeLifecycleState`):

**Happy path:** `CREATED → REGISTERED → VALIDATED → AUTHORIZED → ALLOCATED → READY → EXECUTING → CHECKPOINT → VERIFYING → CONSENSUS → COMPLETED → SEALED → ARCHIVED`

**Failure path:** `FAILED → RECOVERY → ROLLBACK → RETRY → REVERIFY → CONTINUE`

The `NodeLifecycleTracker` records transitions; each emits an audit event.

---

## Verification pipeline (directed graph)

Every node automatically receives:

```
precondition → dependency → structural → semantic → security
    → execute → output → execution_verify → runtime
    → consensus → audit → state_update → seal
```

Layers expand into harness stages: `{NODE}__relay_{stage}` and `{NODE}__execute`.

### Verification layers (taxonomy)

| Layer | Sub-checks |
| --- | --- |
| Structural | schema, required_fields, dependencies, cycles |
| Semantic | meaning, policies, intent, preconditions |
| Runtime | resources, memory, cpu, gpu, network |
| Security | signature, hash, authentication, authorization, integrity |
| Execution | output, side_effects, state_changes, timing |
| Consensus | verifier quorum, majority decision |
| Audit | ledger, event, timestamp, signature, seal |

---

## Checks and balances

### CheckObject (executable check)

```yaml
checks:
  BufferCheck:
    purpose: Validate buffer integrity
    inputs: [BUFFER_VERIFY_SEQUENCE]
    validation: ["exit == 0"]
    evidence: [buffer_hash]
    recovery_path: BUFFER_VERIFY_SEQUENCE
```

### BalanceObject (consensus)

```yaml
balances:
  ProcessConsensus:
    requires: "2 of 3 verifiers"
    conditions: ["Memory Stable", "Gateway Alive"]
    confidence_threshold: 0.9
```

---

## Typed edges

```yaml
edges:
  - from: BUFFER_VERIFY_SEQUENCE
    to: PROCESS_WAIT_BUFFER_ECHO
    relation: provides_buffer
    data_contract: [BUFFER_READY]
    trust_level: high
    postconditions: ["exists BUFFER_READY"]
    recovery_strategy: rollback
    verification_required: true
```

---

## Recovery subsystem

```yaml
recovery:
  retry: { strategy: exponential, max_attempts: 3, backoff_factor: 2 }
  rollback: { target: BUFFER_VERIFY_SEQUENCE, mode: snapshot }
  alternative_path: { backup_agent: standby }
  escalation: { human_approval: oncall }
```

Strategies: `immediate`, `delayed`, `exponential`, `adaptive`.

Rollback modes: `previous_state`, `snapshot`, `transaction`, `compensation`.

---

## Audit subsystem

```yaml
audit:
  hash: true
  timestamp: true
  signature: true
  event_stream: true
  verification_evidence: true
  consensus_evidence: true
  immutable_ledger: true
```

Produces: event stream, state history, input/output hashes, policy decisions,
verification evidence, compliance report, ledger entries.

---

## Policy taxonomy

Categories (`POLICY_CATEGORIES`): `security`, `privacy`, `resource`, `cost`,
`trust`, `compliance`, `geographic`, `network`, `execution`, `memory`,
`ai_usage`, `human_approval`, `cryptographic`, `audit`.

Policies are **first-class objects** — nodes reference by name, never embed rules.

---

## Event stream

Nothing runs silently. Events include:

`created`, `registered`, `validated`, `authorized`, `started`, `checkpoint`,
`verification_passed`, `consensus_achieved`, `completed`, `sealed`, `archived`,
`failed`, `retry_scheduled`, `rollback`, `recovery_started`, `recovered`,
`governance_applied`, `check_executed`, `audit_recorded`, `recovery_invoked`

---

## Example: full system spec

[`life/spec/init_process_system.graph.yaml`](../life/spec/init_process_system.graph.yaml)

```bash
python3 -m agentflow graph validate life/spec/init_process_system.graph.yaml
python3 -m agentflow graph run life/spec/init_process_system.graph.yaml -v
```

---

## Python API

```python
from agentflow.graph_parser import parse_system_file
from agentflow.graph_compile import compile_system, GraphExecutor

system = parse_system_file("life/spec/init_process_system.graph.yaml")
bundle = compile_system(system)
result = GraphExecutor(bundle).run()
print(result["lifecycle"])  # per-node lifecycle states
print(result["events"])     # full audit event stream
```

---

## Module map (packages)

```
agentflow/
  graph_architecture.py   # SystemExecutionSpec, NodeSpec, GraphEdge, governance
  graph_lifecycle.py      # NodeLifecycleState, tracker
  graph_parser.py         # parse_system, parse_graph
  graph_compile.py        # compile_system, GraphExecutor
  graph_events.py         # event taxonomy
  initialization/         # (roadmap) node implementations
  memory/
  process/
  verification/
  recovery/
  auditing/
```

---

## Implementation status

| Capability | Status |
| --- | --- |
| Governance layer schema | ✅ |
| Complete NodeSpec / GraphEdge | ✅ |
| CheckObject / BalanceObject | ✅ |
| Verification pipeline expansion | ✅ |
| Node lifecycle tracker | ✅ |
| Event stream | ✅ |
| Recovery schema | ✅ (execution wiring partial) |
| Policy categories | ✅ schema |
| Category packages | ⬜ roadmap |
| Parallelization planner | ⬜ roadmap |
| map → system import | ⬜ roadmap |

---

## See also

- [EXECUTABLE_SPEC.md](EXECUTABLE_SPEC.md) — v1 graph DSL
- [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) — runtime architecture
- [LIFE_FRAMEWORK.md](LIFE_FRAMEWORK.md) — life maps
