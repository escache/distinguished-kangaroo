# C-Theory hunt pipeline — blind backtest

Keys tested: N≥67 with pubkey. Δ2 cap = 16 hints per (R2,C2).

## Oracle Δ2 test (correct R2,C2 given)

- N≥105: **0.0%** in top-16 hints (0.0% anywhere in hint list)

## Capped focus export (128 GPU slots, N≥105)

- True slot in top-96: **0.0%** (7 puzzles)

Focus tier uses FUSED ±3% with diverse GPU slot capping (see `wrapped_export.cap_slots_diverse`).

## Summary by tier (full blind)

| Tier | Puzzles | R2 job | Δ2 hint | C1 order | Full slot |
|------|---------|--------|---------|----------|-----------|
| minimal | 1 | 0.0% | 0.0% | 0.0% | 0.0% |
| focus | 17 | 82.4% | 0.0% | 100.0% | 0.0% |
| normal | 17 | 82.4% | 0.0% | 100.0% | 0.0% |

## High-N detail (N≥105)

| N | Tier | R2 | Δ2 rank | C1 rank | Full |
|---|------|----|---------|---------|------|
| 105 | focus | ✓ | — | 1 | ✗ |
| 105 | normal | ✓ | — | 1 | ✗ |
| 110 | focus | ✓ | — | 0 | ✗ |
| 110 | normal | ✓ | — | 0 | ✗ |
| 115 | focus | ✓ | — | 0 | ✗ |
| 115 | normal | ✓ | — | 0 | ✗ |
| 120 | focus | ✓ | — | 1 | ✗ |
| 120 | normal | ✓ | — | 1 | ✗ |
| 125 | focus | ✓ | — | 0 | ✗ |
| 125 | normal | ✓ | — | 0 | ✗ |
| 130 | focus | ✓ | — | 2 | ✗ |
| 130 | normal | ✓ | — | 2 | ✗ |
| 135 | minimal | ✗ | — | — | ✗ |
| 135 | focus | ✓ | — | 0 | ✗ |
| 135 | normal | ✓ | — | 0 | ✗ |

## Focus-tier misses

- N=67: R2=✗ Δ2=✗ C1 rank=0
- N=68: R2=✓ Δ2=✗ C1 rank=0
- N=69: R2=✓ Δ2=✗ C1 rank=0
- N=70: R2=✗ Δ2=✗ C1 rank=0
- N=75: R2=✓ Δ2=✗ C1 rank=0
- N=80: R2=✗ Δ2=✗ C1 rank=1
- N=85: R2=✓ Δ2=✗ C1 rank=1
- N=90: R2=✓ Δ2=✗ C1 rank=0
- N=95: R2=✓ Δ2=✗ C1 rank=1
- N=100: R2=✓ Δ2=✗ C1 rank=0
- N=105: R2=✓ Δ2=✗ C1 rank=1
- N=110: R2=✓ Δ2=✗ C1 rank=0
- N=115: R2=✓ Δ2=✗ C1 rank=0
- N=120: R2=✓ Δ2=✗ C1 rank=1
- N=125: R2=✓ Δ2=✗ C1 rank=0
- N=130: R2=✓ Δ2=✗ C1 rank=2
- N=135: R2=✓ Δ2=✗ C1 rank=0
