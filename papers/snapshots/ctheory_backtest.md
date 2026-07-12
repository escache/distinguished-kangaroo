# C-Theory Backtest — All Known Puzzle Keys

**82** solved keys decomposed (N=1..130)

## Universal laws by tier

| Tier | N | C1∈{{0,1,2}} | C2∈{{0,1,2}} | D1<R1² | Δ2<R2² |
|------|---|------------|------------|--------|---------|
| all | 82 | NO (max 6) | NO (max 6) | YES | YES |
| ≥20 | 63 | YES | NO (max 3) | YES | YES |
| ≥67 | 16 | YES | YES | YES | YES |

> C1/C2 ∈ {0,1,2} fails only on **tiny N** (R1,R2 < ~20) where the cubic floor> decomposition collapses. For hunt tiers **N≥67**, the law holds 100%.

## S3 formula

- S3 = floor(2^((N-1)/27)) exact: **81/82**
- S3 within ±1: **82/82**

## log₂(R2) ≈ (N−1)/9

- Mean error α: **0.0319**
- Range: [-0.2222, 0.1027]
- Fitted: log₂(R2) = **0.1122·N + -0.1408**

## Leave-one-out FUSED R2 prediction (N≥40)

- Tested: **43** puzzles
- True R2 in ±1% window: **53.5%**
- Mean |error|: **2.56%**
- Max |error|: **9.79%**

| N | R2 true | R2 pred | Error% | In ±1% window |
|---|---------|---------|--------|---------------|
| 40 | 21 | 19 | -9.79% | ✓ |
| 41 | 22 | 23 | +3.59% | ✓ |
| 42 | 24 | 24 | -0.55% | ✓ |
| 43 | 26 | 27 | +3.47% | ✓ |
| 44 | 29 | 31 | +6.83% | ✓ |
| 45 | 30 | 32 | +6.15% | ✓ |
| 46 | 33 | 33 | -1.10% | ✓ |
| 47 | 36 | 37 | +1.73% | ✓ |
| 48 | 38 | 41 | +7.59% | ✓ |
| 49 | 42 | 42 | +0.22% | ✓ |
| 50 | 43 | 43 | +0.89% | ✓ |
| 51 | 50 | 50 | +0.63% | ✗ |
| 52 | 54 | 52 | -3.53% | ✗ |
| 53 | 57 | 56 | -1.41% | ✓ |
| 54 | 59 | 60 | +2.28% | ✓ |
| 55 | 67 | 66 | -1.05% | ✓ |
| 56 | 70 | 71 | +1.92% | ✓ |
| 57 | 80 | 79 | -1.55% | ✗ |
| 58 | 83 | 84 | +0.58% | ✓ |
| 59 | 93 | 88 | -5.00% | ✗ |
| 60 | 101 | 96 | -4.54% | ✗ |
| 61 | 104 | 103 | -0.60% | ✓ |
| 62 | 116 | 115 | -0.97% | ✗ |
| 63 | 127 | 121 | -5.07% | ✗ |
| 64 | 137 | 136 | -0.97% | ✗ |
| 65 | 146 | 144 | -1.41% | ✗ |
| 66 | 153 | 156 | +2.13% | ✓ |
| 67 | 172 | 170 | -1.35% | ✗ |
| 68 | 182 | 185 | +1.65% | ✗ |
| 69 | 188 | 192 | +2.13% | ✗ |
| 70 | 214 | 210 | -2.04% | ✗ |
| 75 | 304 | 316 | +3.80% | ✓ |
| 80 | 469 | 456 | -2.85% | ✗ |
| 85 | 651 | 681 | +4.58% | ✗ |
| 90 | 984 | 939 | -4.61% | ✗ |
| 95 | 1,433 | 1,460 | +1.90% | ✓ |
| 100 | 2,120 | 2,064 | -2.66% | ✗ |
| 105 | 3,132 | 3,120 | -0.38% | ✗ |
| 110 | 4,686 | 4,516 | -3.63% | ✗ |
| 115 | 6,809 | 6,809 | +0.00% | ✓ |
| 120 | 9,906 | 9,864 | -0.43% | ✓ |
| 125 | 14,965 | 14,638 | -2.19% | ✗ |
| 130 | 21,782 | 21,714 | -0.31% | ✓ |

## Ratio distributions (N≥20)

- **D1/R1²**: mean=0.482, range=[0.002, 0.953] (high variance — weak predictor)
- **Δ2/R2²**: mean=0.485, range=[0.019, 0.999] (high variance — weak predictor)

## Coefficient frequencies

- C1: {0: 28, 1: 24, 2: 28}
- C2: {0: 32, 1: 24, 2: 19}
- γ3 values seen: [0, 1, 2, 3, 4, 5, 6]

## TRAILING_138 metadata

- TRAILING = `0x677c41c59a37363851bba21a2db1a8eb95`
- LOW71 = `0x51bba21a2db1a8eb95`
- Decomposes to R2=**32,003**, C2=0, Δ2=55,703,163
- In puzzle #135 range: **True**

## Unsolved target predictions

### Puzzle #71
- Address: `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`
- Pubkey: **NO (address-only)**
- FUSED R2 ≈ **224**, window **221–225**
### Puzzle #135
- Address: `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`
- Pubkey: **yes**
- FUSED R2 ≈ **31,342**, window **31,028–31,654**
- TRAILING R2 hint: **32,003** (outside ±1% FUSED window)

## R2 growth every +5 puzzle tiers (N≥67)

| From N | To N | R2 ratio |
|--------|------|----------|
| 70 | 75 | 1.4206 |
| 75 | 80 | 1.5428 |
| 80 | 85 | 1.3881 |
| 85 | 90 | 1.5115 |
| 90 | 95 | 1.4563 |
| 95 | 100 | 1.4794 |
| 100 | 105 | 1.4774 |
| 105 | 110 | 1.4962 |
| 110 | 115 | 1.4531 |
| 115 | 120 | 1.4548 |
| 120 | 125 | 1.5107 |
| 125 | 130 | 1.4555 |

## Puzzle #71 — LOW71 metadata hint

- LOW71 = `0x51bba21a2db1a8eb95` (in puzzle range: **True**)
- If decomposed as key: R2≈**225** vs FUSED R2≈**224**
- LOW71 is NOT the key; decomposition is metadata hint only

## Key takeaways

1. **Cubic identity holds 100%** on all 82 solved keys — exact, not approximate.
2. **C1, C2 ∈ {0,1,2} for N≥67** (fails only on tiny puzzles with R1,R2 < ~20).
3. **FUSED R2**: mean |error| ~2.6%, but only 54% land in ±1% window — use **±2–5%** for phase 2.
4. **D1/R1² and Δ2/R2² are NOT stable** (range 0.02–1.0) — do not use ratio heuristics.
5. **TRAILING R2=32,003 vs FUSED R2=31,342** for #135 — include both in search window.
6. **Puzzle #71**: no pubkey; only phases 0–2 + address verification apply.
