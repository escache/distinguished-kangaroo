# AgentFlow language (v0)

AgentFlow (``.af``) is a small language for **verified action graphs**: named
actions with explicit responsibilities, optional implementations (``do``), runtime
gates (``gate``), and flows that compose them into pipelines.

Programs compile to the existing agentflow runtime:

```
.af source  →  parse  →  compile  →  Spec + ProcessRegistry + guard  →  Harness
```

This is the intended substrate for building a richer language — not a product UI.

## Design principles

1. **Every action is named and documented** — ``responsibility`` is required prose.
2. **Dependencies are explicit** — ``depends_on`` declares order constraints.
3. **Verification is syntactic** — ``gate`` predicates are checked by the runtime
   after each step; they are not optional comments.
4. **Flows are programs** — ``flow`` blocks define ordered pipelines (``a -> b -> c``).
5. **Small surface, real execution** — ``do`` maps to a tiny stdlib (``set``, ``shell``,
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
  gate: <predicate>                            # optional, repeatable (AND semantics)
}
```

**``gate`` predicates (v0):**

| Form | Example | Meaning |
| --- | --- | --- |
| comparison | `exit == 0` | Compare a ref to a literal |
| comparison | `run_tests.exit == 0` | Dotted ref into context state |
| comparison | `version == "1.4.2"` | Works after ``set(version = ...)`` |
| existence | `exists version` | Ref must not be ``None`` |
| multiple lines | several `gate:` lines | **All** must pass (AND) |

Gates are always enforced by the **harness guard** after each step runs — including
gate-only components (which execute ``noop()`` then have their gates checked).
There is no separate code path for “check-only” components.
```

**``do`` implementations (v0 stdlib):**

| Form | Meaning |
| --- | --- |
| `set(key = "value")` | Write a value into the shared runtime context |
| `shell("cmd")` | Run a shell command; records ``exit``, ``stdout``, ``stderr`` |
| `check(ref == value)` | Assert a condition against context (no side effects) |
| `noop()` | Record execution only |

If a component has a ``gate`` but no ``do``, the compiler emits a ``check`` step
from the gate expression.

### Flows

```af
flow <name> {
  stage_a -> stage_b -> stage_c
}
```

Alternate form:

```af
flow <name> {
  stages: stage_a -> stage_b -> stage_c
}
```

### Gates

Gates are postconditions evaluated after an action runs (when the component also
has a ``do``), or compiled into ``check`` steps (when ``do`` is omitted).

```af
gate: exit == 0              # after shell — refers to this step's exit code
gate: run_tests.exit == 0    # dotted ref into context state
```

Supported operators: ``==``, ``!=``, ``<``, ``>``, ``<=``, ``>=``.

Literals: integers, floats, ``true``, ``false``, ``null``, quoted strings.

## Example program

See [`examples/deploy.af`](../examples/deploy.af) (~25 lines):

```af
component set_version {
  responsibility: "Pin the version being deployed"
  do: set(version = "1.4.2")
  gate: exists version
  gate: version == "1.4.2"
}

component run_tests {
  responsibility: "Run the test suite"
  depends_on: set_version
  do: shell("true")
  gate: exit == 0
}

component tests_passed {
  responsibility: "Gate — tests must have exited zero"
  depends_on: run_tests
  gate: exists run_tests.exit
  gate: run_tests.exit == 0
}

component finish {
  responsibility: "Pipeline complete"
  depends_on: tests_passed
  do: noop()
  gate: exists version
}

flow deploy {
  set_version -> run_tests -> tests_passed -> finish
}
```

## Running

```bash
# Execute the program (real shell + gates)
python3 -m agentflow harness examples/deploy.af

# Compile to spec TOML (IR)
python3 -m agentflow parse examples/deploy.af -o deploy.toml

# Lint the recovered spec
python3 -m agentflow lint examples/deploy.af
```

## Compilation model

| Language construct | Runtime artifact |
| --- | --- |
| `component` | ``Component`` in ``Spec`` + ``ProcessFn`` in ``ProcessRegistry`` |
| `do: shell(...)` etc. | Real process via ``steptypes`` (same as runbooks) |
| `gate:` | Harness ``guard`` on **every** component that declares one |
| multiple `gate:` | AND semantics — all must pass |
| `gate:` without `do` | ``noop()`` process + harness guard (unified path) |
| `flow` | ``Flow`` with ordered ``stages`` |
| `depends_on` | ``Component.depends_on`` (DAG edges for lint / ``--dag``) |

## What's next (not in v0)

- Functions / parameters on flows (`flow deploy(version: string)`)
- User-defined types and richer ``verify`` predicates
- Agent emission rules (constrained IR + repair loop)
- Stdlib beyond ``set`` / ``shell`` / ``check`` / ``noop``
- Surface syntax for policies (allow/deny per action class)

## Relation to other formats

| Format | Role |
| --- | --- |
| **``.af``** | Human/agent-authored **source language** |
| **``.toml`` spec** | Compiled **IR** for harness/agent tools |
| **``.txt`` notes** | Legacy heuristic import (architecture documents) |
| **runbook JSON** | Application-layer ops recipes (stdlib hosts, not the language) |
