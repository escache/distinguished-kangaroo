# `cursor/ctheory-self-improve-agents-ac93` — `ctheory_sim` self-improvement loop

| | |
| --- | --- |
| Pull request | [#80 — Add C-Theory self-improvement agents and ctheory_sim loop](https://github.com/escache/distinguished-kangaroo/pull/80) (draft) |
| Commits ahead of merge base | 1 |
| Behind `main` | 0 |
| Files changed | 16 (+1,301 / −1) |
| Last commit | 2026-07-30, Cursor Agent |

Ports the [`shor_sim`](Shor-Simulation.md) measure → analyse → improve loop onto
the C-Theory hunt, so its search parameters are tuned from measured results rather
than chosen by hand.

## The `ctheory_sim` package

Deliberately mirrors `shor_sim/` module for module:

| Module | Role |
| --- | --- |
| `empirical.py` | Blind hunt simulation against solved puzzle keys |
| `analysis.py` | Wilson-bound success rate, optimal Δ2 hint count and R2 window |
| `improvement.py` | Rule-based tuning: increase, align, decrease, stable |
| `loop.py` | `self_improving_ctheory()`, ramping `min_n` each generation |
| `reporting.py` | JSONL logs and trajectory tables |
| `cli.py` | `python3 -m ctheory_sim.cli run` |

Parameters tuned each generation: `max_delta2_hints`, `r2_pct`, `tier`,
`max_slots`.

The important design property is that the empirical phase is a **blind** hunt on
keys that are already solved — the simulation never sees the answer it is trying
to recover, which is what makes the resulting success rates meaningful. That
directly addresses the in-sample leakage that
[`cursor/ctheory-puzzle140-math-7f0b`](Branch-cursor-ctheory-puzzle140-math-7f0b.md)
found in the older backtest.

## Cursor agents

Five agent definitions under `.cursor/agents/`:

| Agent | Purpose |
| --- | --- |
| `ctheory-pipeline-optimizer` | Meta-orchestrator across all stages |
| `ctheory-backtest-agent` | 82-key structural validation |
| `ctheory-hunt-sim-agent` | Blind R2/Δ2/C1 recovery simulation |
| `ctheory-parameter-agent` | Drives the `ctheory_sim` loop |
| `ctheory-export-agent` | Validates a GPU manifest before deploy |

## AgentFlow runbook

`examples/ctheory_improve_runbook.json` chains backtest → math validation → hunt
simulation → self-improvement → export → a pytest gate, and is registered as
`ctheory_improve` in `agentflow.toml`. This is one of the few places where
[AgentFlow](AgentFlow.md) is used to govern the research pipeline rather than
demonstrated on toy examples.

## Running it

```bash
python3 -m ctheory_sim.cli run --max-gens 12 -v \
    --jsonl output/ctheory_improve_log.jsonl

python3 -m agentflow runbook examples/ctheory_improve_runbook.json
```

## Tests

`tests/test_ctheory_sim_loop.py` adds 7 tests over the empirical, analysis,
improvement and loop stages. The PR reports all 23 C-Theory tests passing.

## Landing considerations

* `pyproject.toml` gains `ctheory_sim` in `[tool.setuptools] packages`, so the
  new package installs alongside `agentflow` and `shor_sim`.
* The value of the loop is bounded by the value of the parameters it tunes. If
  the [retraction](Evidence-and-Claims.md#claim-1--the-c-theory-speedup-was-retracted)
  holds, optimising slot counts and Δ2 hint budgets is optimising a search that is
  more expensive than plain kangaroo. The blind-hunt harness would then be most
  useful as a *measurement* of that, which it is well suited to.
* No conflicts: zero commits behind `main`.

## Related

* [Shor simulation](Shor-Simulation.md) — the pattern this copies
* [AgentFlow](AgentFlow.md)
* [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md)
