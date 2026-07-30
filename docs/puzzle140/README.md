# Puzzle #140 — diagram hub

Live calibration: [`output/puzzle140_calibration.json`](../output/puzzle140_calibration.json)  
Full playbook: [`output/puzzle140_playbook.md`](../output/puzzle140_playbook.md)  
**PDF fact sheet:** [`output/puzzle140_factsheet.pdf`](../output/puzzle140_factsheet.pdf)

## Index

| # | Diagram | Section |
|---|---------|---------|
| 1 | Confidence tiers (I / II / III) | playbook § Diagram 1 |
| 2 | Phase 0→3 pipeline | playbook § Diagram 2 |
| 3 | Single slot anatomy | playbook § Diagram 3 |
| 4 | Anchor tier table | playbook § Diagram 4 |
| 5 | GPU parallel layout | playbook § Diagram 5 |
| 6 | Escalation decision tree | playbook § Diagram 6 |
| 7 | D1 → k recovery sequence | playbook § Diagram 7 |
| 8 | Repo / tooling map | playbook § Diagram 8 |

## Regenerate

```bash
python3 scripts/setup_puzzle140.py
```

## ASCII overview

```
 Bitcoin Puzzle #140  [2^139 .. 2^140)
        │
        ▼
 ┌────────────────── C-Theory ──────────────────┐
 │ Phase 0: S₃=35, S₄=3      │
 │ Phase 1: R₂ ≈ 46,488 (FUSED) │
 │ Phase 2: Δ₂ hints (needs k135 calibration)   │
 │ Phase 3: D1 kangaroo ~2^49 ops/slot          │
 └──────────────────────────────────────────────┘
        │
        ▼
 8× A100 ──► RCKangaroo ──► D1 ──► k140
```
