# CSP hunt — variable ordering backtest

Keys tested: N≥75 (pubkey puzzles with private keys)
Narrowing preset: `two_phase`
Δ₂ hint cap: 16

## Ordering summary

| Ordering | Found | Δ₂ hint hit | Prune rate @ #135 | Slots emitted @ #135 |
|----------|------:|------------:|-------------------:|---------------------:|
| `phase_default` | 3/13 | 7/13 | 0.0 | 96 |
| `r2_first` | 3/13 | 7/13 | 0.0 | 96 |
| `c2_first` | 3/13 | 7/13 | 0.0 | 96 |
| `delta2_first` | 0/13 | 7/13 | 0.0 | 0 |
| `c1_first` | 3/13 | 7/13 | 0.0 | 96 |

## Architecture

- Σ (TierSurface) — anchor tower + narrowing presets
- CSP solver — variable assignment + prune accounting
- HuntSlot — (R₂,C₂,Δ₂,C₁) + D₁ band → GPU manifest
- BEC — bounded ECDLP certificate envelope

_Inject constraints via CSPSolver.add_constraint() instead of editing phase-0/1/2/3 scripts._

## Per-ordering prune breakdown @ #135

## Constraint graph

Variables: 6 · Constraints: 9

Full graph: `output/csp_hunt_graph.json`