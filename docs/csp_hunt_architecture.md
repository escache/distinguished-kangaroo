# CSP hunt architecture

The C-Theory hunt pipeline is modeled as a **constraint satisfaction problem**
(CSP) so narrowing filters (γ₃ bands, FUSED windows, D₁ ratio bands) can be
injected at runtime without editing phase-0/1/2/3 scripts.

## Layers

```
┌─────────────────────────────────────────────────────────────┐
│  Σ  TierSurface — anchor tower S₃…S₈ (deterministic in N)  │
├─────────────────────────────────────────────────────────────┤
│  CSP graph — variables + injectable constraints             │
│    kangaroo_solver/csp/graph.py                             │
├─────────────────────────────────────────────────────────────┤
│  CSPSolver — backtracking + prune accounting                │
│    kangaroo_solver/csp/solver.py                            │
├─────────────────────────────────────────────────────────────┤
│  HuntSlot / HuntStack — GPU manifest + BEC envelope         │
│    kangaroo_solver/ctheory_stack/                           │
└─────────────────────────────────────────────────────────────┘
```

## Variables

| Variable | Domain | Depends on |
|----------|--------|------------|
| `gamma3` | γ₃ ∈ {0…6} (filtered) | — or derived from `r2` |
| `r2` | feasible lattice (~2,429 @ #135) | `gamma3` when ordered first |
| `c2` | {0,1,2} search order | `r2` |
| `delta2` | strategic hint list (capped) | `r2`, `c2` |
| `c1` | {0,1,2} search order | `r2`, `c2`, `delta2` |
| `d1_phase` | {1,2} for two-phase D₁ | full slot |

## Constraints (injectable)

| ID | Tier | Purpose |
|----|------|---------|
| `gamma3_filter` | I | allow / exclude γ₃ bands |
| `fused_window` | II | R₂ within FUSED ± pct |
| `r2_feasible_lattice` | I | membership in Tier I lattice |
| `delta2_feasible` | I | Phase-2 interval vs puzzle range |
| `delta2_hint_cap` | II | cap hint enumeration |
| `d1_band` | I | D₁ narrowing preset |

Add custom constraints without phase rewrites:

```python
from kangaroo_solver.csp import CSPConfig, CSPSolver

solver = CSPSolver(CSPConfig(puzzle=135, narrowing="two_phase"))

def d1_ratio_cap(assignment):
    # example: reject slots outside calibrated high-N band
    return True

solver.add_constraint("d1_ratio_cap", d1_ratio_cap)
jobs, stats = solver.build_jobs()
print(stats.prune_rate, stats.prune_by_constraint)
```

## Variable orderings

Backtested via `backtest_csp_orderings.py`:

| Name | Order | Notes |
|------|-------|-------|
| `phase_default` | γ₃ → R₂ → C₂ → Δ₂ → C₁ | mirrors Tier I ladder |
| `r2_first` | R₂ → C₂ → Δ₂ → C₁ → γ₃ | legacy job-builder shape |
| `c2_first` | C₂ → γ₃ → R₂ → Δ₂ → C₁ | stress C₂-led pruning |
| `delta2_first` | Δ₂ → R₂ → C₂ → C₁ → γ₃ | high prune (hints before context) |
| `c1_first` | C₁ → R₂ → C₂ → Δ₂ → γ₃ | high prune |

Artifacts:

- `output/csp_hunt_graph.json` — constraint graph
- `output/csp_ordering_backtest.json` — per-key recall + prune metrics
- `output/csp_ordering_backtest.md` — human summary

## Migration from phase scripts

| Before | After |
|--------|-------|
| Edit `research.py` narrowing presets | `CSPConfig(narrowing=...)` or `solver.add_constraint()` |
| Hard-coded `c2_search_order` in `build_research_jobs` | CSP domain from `c2_search_order()` |
| Phase-2 Δ₂ cap in hunt export | `CSPConfig(max_delta2=16)` |
| D₁ band in `compose_hunt_stack` | inject `d1_band` constraint or `d1_preset` on config |

`compose_hunt_stack(..., use_csp=True)` optionally builds slot priorities via
`build_hunt_jobs_csp()` instead of `build_research_jobs()`.

## CLI

```bash
python3 backtest_csp_orderings.py
python3 backtest_csp_orderings.py --narrowing fused_3pct --min-n 105
python3 backtest_csp_orderings.py --graph-only
```
