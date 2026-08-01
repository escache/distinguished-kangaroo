# AgentFlow language (v1)

AgentFlow (``.af``) is a small language for **verified action graphs**: named
actions with explicit responsibilities, optional implementations (``do``), runtime
gates (``gate``), and flows that compose them into pipelines.

Programs compile to the existing agentflow runtime:

```
.af source  →  parse (AST)  →  typecheck  →  compile  →  Spec + ProcessRegistry + guard  →  Harness
```

This is the intended substrate for building a richer language — not a product UI.

For full system architecture, governance, and operations, see
[`docs/TECHNICAL_GUIDE.md`](TECHNICAL_GUIDE.md).

## Design principles

1. **Every action is named and documented** — ``responsibility`` is required prose.
2. **Dependencies are explicit** — ``depends_on`` declares order constraints.
3. **Verification is syntactic** — ``gate`` predicates are checked by the runtime
   after each step; they are not optional comments.
4. **Context schemas are explicit** — ``produces`` declares which refs downstream
   gates may use; the compiler rejects unknown refs before execution.
5. **Flows are programs** — ``flow`` blocks define ordered pipelines (``a -> b -> c``),
   optionally with typed parameters.
6. **Small surface, real execution** — ``do`` maps to a tiny stdlib (``set``, ``shell``,
   ``check``, ``noop``) that runs through the same harness as everything else.

## Syntax

### Comments

```af
# line comment
```

### Components

```af
component <name> {
  responsibility: "Human-readable purpose"
  depends_on: other_action, another_action   # optional
  verify: "Design-time contract note"         # optional, repeatable
  do: <implementation>                        # optional
  produces: field_a, field_b                   # optional — exported context schema
  policy: production, staging                 # optional — allowed policy environments
  approve: oncall                             # optional — human approval token
  gate: <predicate>                            # optional, repeatable (AND semantics)
}
```

**``produces``** — declares which fields this step exports to downstream gates.
Shell steps that omit ``produces`` can still gate on their own ``exit`` / ``stdout`` /
``stderr`` at compile time, but **downstream** components must see exported fields via
``produces`` (or scalar keys from ``set()``).

**``policy``** — tags the component with allowed policy profile names. At runtime the
harness rejects the step when the active policy environment is not listed.

**``approve``** — requires a human approval token before the step runs. Satisfied by
``AGENTFLOW_APPROVE=<token>`` in the environment or an approval entry in context.

**``gate`` predicates:**

| Form | Example | Meaning |
| --- | --- | --- |
| comparison | `exit == 0` | Compare a ref to a literal (current step) |
| comparison | `run_tests.exit == 0` | Dotted ref into exported context |
| comparison | `version == "1.4.2"` | Works after ``set(version = ...)`` |
| existence | `exists version` | Ref must not be ``None`` |
| substring | `build.stdout contains "building"` | String ref must contain the literal |
| multiple lines | several `gate:` lines | **All** must pass (AND) |

Gate failures cite the source line: ``gate failed: ... (.af:14)``.

Gates are always enforced by the **harness guard** after each step runs — including
gate-only components (which execute ``noop()`` then have their gates checked).

**``do`` implementations (stdlib):**

| Form | Meaning |
| --- | --- |
| `set(key = "value")` | Write a value into the shared runtime context |
| `set(key = $param)` | Resolve a flow parameter or context ref at runtime |
| `shell("cmd")` | Run a shell command; records ``exit``, ``stdout``, ``stderr`` |
| `life("COMPONENT")` | Run a life-framework operational adapter (real I/O, not echo stub) |
| `check(ref == value)` | Assert a condition against context (no side effects) |
| `noop()` | Record execution only |

If a component has a ``gate`` but no ``do``, the compiler emits ``noop()`` and
enforces gates through the harness guard (unified path).

### Flows

```af
flow <name> {
  stage_a -> stage_b -> stage_c
}
```

Parameterized flows:

```af
flow deploy(version: string) {
  set_version -> run_tests -> finish
}
```

Inline form (single-line body):

```af
flow smoke { a -> b }
```

Pass parameters at runtime (defaults apply when omitted):

```bash
python3 -m agentflow harness examples/deploy.af
python3 -m agentflow harness examples/deploy.af --param version=2.0.0
```

Import shared components:

```af
import "common.af"
```

Alternate multi-line form:

```af
flow <name> {
  stages: stage_a -> stage_b -> stage_c
}
```

### Compile-time type checking

Before compilation, the compiler validates every ``gate`` expression against the
accumulated context schema along each flow:

- Unknown scalar refs (e.g. ``exists ghost``) are rejected.
- Unknown struct fields (e.g. ``build.stderr`` when ``build`` has no ``produces:``)
  are rejected with a message naming the missing export.
- Flow-order violations (``depends_on`` stage not yet run) are rejected.

Type errors surface as ``ValueError: typecheck failed: ...`` with ``file:line`` locations.

## Example program

See [`examples/deploy.af`](../examples/deploy.af) — a parameterized six-stage deploy
pipeline with context schemas and cross-step gates:

```bash
python3 -m agentflow harness examples/deploy.af --param version=1.4.2
```

For a failing gate demo:

```bash
python3 -m agentflow harness examples/deploy_fail.af   # exits 2
```

## Running

```bash
# Execute the program (real shell + gates)
python3 -m agentflow harness examples/deploy.af --param version=1.4.2

# Compile to spec TOML (IR — includes impl + gates + produces)
python3 -m agentflow parse examples/deploy.af -o deploy.toml

# Re-run from compiled TOML (same registry, not scaffold stubs)
python3 -m agentflow harness deploy.toml --param version=1.4.2

# Lint the recovered spec
python3 -m agentflow lint examples/deploy.af
```

## Compilation model

| Language construct | Runtime artifact |
| --- | --- |
| `component` | ``Component`` in ``Spec`` + ``ProcessFn`` in ``ProcessRegistry`` |
| `do: shell(...)` etc. | Real process via ``steptypes``; stored as ``impl`` in TOML |
| `produces:` | ``Component.produces`` — context schema for typecheck + docs |
| `policy:` / `approve:` | ``Component.policies`` / ``Component.approve`` — harness gates |
| `gate:` | Harness ``guard`` on **every** component that declares one |
| multiple `gate:` | AND semantics — all must pass |
| `gate:` without `do` | ``noop()`` process + harness guard (unified path) |
| `flow` | ``Flow`` with ordered ``stages`` and optional ``params`` |
| `depends_on` | ``Component.depends_on`` (DAG edges for lint / ``--dag``) |

## What's next (not in v1)

- Conditional gates and user-defined types
- Full MCP server exposing `PolicyWrappedTool`
- Approval UI in dashboard (CLI `resume` available now)
- Stdlib beyond ``set`` / ``shell`` / ``check`` / ``noop``
- Distributed workers (Temporal-style)

## Relation to other formats

| Format | Role |
| --- | --- |
| **``.af``** | Human/agent-authored **source language** |
| **``.toml`` spec** | Compiled **IR** for harness/agent tools (includes ``impl`` + ``gates``) |
| **``.txt`` notes** | Legacy heuristic import (architecture documents) |
| **runbook JSON** | Application-layer ops recipes (stdlib hosts, not the language) |
