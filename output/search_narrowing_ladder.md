# Search space narrowing ladder (#135)

Goal: **shrink** candidates using Tier I constraints with LOO validation.

Full feasible R₂ lattice: **2,429**
FUSED R₂: **31,341.48**

| Preset | R₂ count | Reduction | LOO (N≥75) | TRAILING? |
|--------|----------|-----------|------------|-----------|
| `full` | **2,429** | 0.0% | 13/13 (100.0%) | ✓ |
| `drop_g3_3` | **2,335** | 3.9% | 11/13 (84.6%) | ✓ |
| `gamma3_seq` | **1,922** | 20.9% | 10/13 (76.9%) | ✓ |
| `fused_3pct` | **1,880** | 22.6% | 9/13 (69.2%) | ✓ |
| `fused_1pct` | **626** | 74.2% | 4/13 (30.8%) | — |
| `gamma3_1` | **961** | 60.4% | 3/13 (23.1%) | — |
| `two_phase` | **1,195** | 50.8% | 7/13 (53.8%) | ✓ |

## Recommended GPU tiers

| Tier | Preset | R₂ cap | Slots (96 cap, C1=2) |
|------|--------|--------|----------------------|
| `minimal` | fused_1pct | 1 | 1 |
| `narrow` | **two_phase** | 1,195 | 96 distinct R₂ |
| `narrow --aggressive` | fused_1pct | 626 | 96 (subset) |

## Default narrow export

- Preset: `two_phase`
- R₂ in preset: **1,195**
- Exported slots: **96**
- Raw cost (96 cap): **n/a (no provider price)** / ~72h

**two_phase** = γ3=1∩FUSED±1% (626) then γ3=2∩FUSED±3%\phase1 (569).
Covers FUSED center and TRAILING band without TRAILING-first ordering.
