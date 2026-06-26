# agentflow

Turn loose architecture notes into a **machine-readable spec** that a coding
agent can consume, then run a **self-verifying agent pipeline** over the flows in
that spec.

This started from a simple question: *how could an abstract "system framework"
document be useful today in a way that's in demand for agentic coding?* The
answer this repo implements: coding agents succeed far more often when every
component declares its **responsibility, inputs/outputs, dependencies, and how
its output should be verified** — and when pipelines insert a **verification gate
between every step** instead of blindly trusting the previous one. `agentflow`
extracts that structure from notes and runs it.

## What it does

```
raw notes  --(parser)-->  Spec (components + flows)  --(orchestrator + agents)-->  verified outputs
```

1. **Parse** hierarchical "tree" docs and arrow-style data-flow mappings
   (`A -> B -> C`, `\--> TARGET`) into structured components and ordered flows.
2. **Contract** every component with derived `kind`, a `responsibility`, wired
   `depends_on`/`inputs`/`outputs`, and concrete `verify` checks.
3. **Lint** the spec for cycles, orphans, and undefined references so an agent
   doesn't trip over a broken graph.
4. **Run** agents either along a flow or across the whole **dependency DAG**
   (topological order), with a verifier gate after each step that retries with
   feedback (critique) until the contract is met.
5. **Export** the spec as `AGENTS.md`, a Markdown reference, or a Mermaid graph —
   the artifacts a coding agent (Cursor, Claude Code, …) actually consumes.

The package is **dependency-free** and runs fully offline using a deterministic
`EchoAgent`, so it works in CI without any API keys. A real model plugs in via
the `LLMAgent` seam.

## Install

```bash
pip install -e .          # or: pip install -e ".[dev]" for tests
```

No third-party runtime dependencies are required (Python 3.10+).

## CLI

```bash
# Parse notes into a structured spec (stdout or a file)
python -m agentflow parse specs/life_framework.txt -o spec.json

# List the components and flows that were recovered
python -m agentflow list specs/life_framework.txt

# Lint the spec: cycles, orphans, undefined references, stats (CI-gateable)
python -m agentflow lint specs/life_framework.txt --strict

# Export agent-ready context / diagrams
python -m agentflow export specs/life_framework.txt -f agents-md -o AGENTS.md
python -m agentflow export specs/life_framework.txt -f mermaid --graph deps

# Run a single flow through the build + verify gates
python -m agentflow run specs/life_framework.txt --flow flow_002 --max-attempts 2

# Run every flow and write a JSON run report
python -m agentflow run spec.json --all --report run_report.json

# Build every component once, in dependency (topological) order
python -m agentflow run spec.json --dag
```

## Library

```python
from agentflow import parse_file, Orchestrator, EchoAgent, Verifier

spec = parse_file("specs/life_framework.txt")

orch = Orchestrator(spec, agent=EchoAgent(), verifier=Verifier(), max_attempts=3)
report = orch.run_flow(spec.flows[0])
print(report.summary)
```

### Plugging in a real model

`LLMAgent` accepts any `complete(prompt) -> str` callable, so you can wire it to
the model of your choice. With no callable it falls back to the offline agent.

```python
from agentflow.agents import LLMAgent

def complete(prompt: str) -> str:
    ...  # call your LLM / coding model here, return the generated code

orch = Orchestrator(spec, agent=LLMAgent(complete))
```

### Custom verification gates

The verifier is where you encode your team's "definition of done". Pass extra
checks that receive the component and the agent's result:

```python
from agentflow import Verifier

def must_have_tests(component, result):
    ok = "def test_" in result.artifact
    return ok, "artifact must include a test"

verifier = Verifier(custom_checks=[must_have_tests])
```

## Demo

```bash
python examples/run_life_framework.py
```

## Layout

| Path | Purpose |
| --- | --- |
| `agentflow/schema.py` | `Component` / `Flow` / `Spec` data model + JSON (de)serialization |
| `agentflow/parser.py` | Notes → structured spec |
| `agentflow/analysis.py` | Topological order, cycle/orphan detection, `lint` |
| `agentflow/agents.py` | Agent protocol, offline `EchoAgent`, `LLMAgent` seam, `Verifier` |
| `agentflow/orchestrator.py` | Self-verifying flow + dependency-DAG runner |
| `agentflow/exporters.py` | `AGENTS.md` / Markdown / Mermaid exporters |
| `agentflow/cli.py` | `parse` / `list` / `lint` / `export` / `run` commands |
| `specs/life_framework.txt` | Source notes used in the demo |
| `tests/` | Parser + orchestrator tests |

## Tests

```bash
python -m pytest -q
```

## Design notes / limitations

- The parser is heuristic. It recovers structure from semi-formal notes; it does
  not validate that the *content* is meaningful. Garbage in, structured garbage
  out — but now diffable and agent-consumable.
- Generic node names (e.g. `PROCESS_X_VERIFY_28`) should be renamed to real
  domain concepts to be genuinely useful to an agent.
- `EchoAgent` scaffolds stubs only; it exists to exercise the pipeline and to be
  a deterministic baseline. Swap in `LLMAgent` for real generation.
