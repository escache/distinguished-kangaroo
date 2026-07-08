# Search space narrowing ladder (#135)

Goal: **shrink** candidates using Tier I constraints, not only reorder.

Full feasible R₂ lattice: **2,429**
FUSED R₂: **31,341.48**

| Preset | Filters | R₂ count | Reduction |
|--------|---------|----------|-----------|
| `full` | none | **2,429** | 0.0% |
| `drop_g3_3` | exclude γ3∈(3,) | **2,335** | 3.9% |
| `gamma3_seq` | γ3∈(1, 2), exclude γ3∈(3,) | **1,922** | 20.9% |
| `fused_3pct` | exclude γ3∈(3,), FUSED±3% | **1,880** | 22.6% |
| `fused_1pct` | exclude γ3∈(3,), FUSED±1% | **626** | 74.2% |
| `gamma3_1` | γ3∈(1,), exclude γ3∈(3,) | **961** | 60.4% |

## GPU slot expansion (narrow tier)

- Preset: `fused_1pct`
- R₂ after filters: **626**
- Exported slots (cap 96): **96**
- Raw cost estimate: **$982** / ~356h

## What does NOT narrow at #135

- Levels 6–8 anchors (all S=1 — no degrees of freedom)
- Puzzle-bounded D1 (still ~90 bits per slot)
- Δ₂ interval from puzzle range (~30 bits width per R₂)

## Recommended order

1. `minimal` — 1 slot, FUSED-nearest R₂
2. `narrow` — FUSED±1% + exclude γ₃=3 + C₂=0 (~626 R₂ ranks)
3. `lattice` — full ranked lattice only if narrow misses
