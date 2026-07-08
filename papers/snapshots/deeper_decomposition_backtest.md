# Deeper C-Theory decomposition backtest

## 1. Level 6 anchor: S6 = floor(2^((N-1)/729))

- Exact on solved keys: **82/82**

## 1b. Level 7 anchor: S7 = floor(2^((N-1)/2187))

- Exact on solved keys: **82/82**

## 1c. TRAILING chain levels 6–7 (#135 metadata)

- S6=1 (formula 1), γ6=0, δ6=0
- S7=1 (formula 1), γ7=0, δ7=0

## 1d. γ6/δ6 sequence (N≥75, solved keys)

| N | S5 | S6 | γ6 | δ6 | δ6/S6² |
|---|-----|-----|-----|-----|--------|
| 75 | 1 | 1 | 0 | 0 | 0.0 |
| 80 | 1 | 1 | 0 | 0 | 0.0 |
| 85 | 1 | 1 | 0 | 0 | 0.0 |
| 90 | 1 | 1 | 0 | 0 | 0.0 |
| 95 | 1 | 1 | 0 | 0 | 0.0 |
| 100 | 1 | 1 | 0 | 0 | 0.0 |
| 105 | 1 | 1 | 0 | 0 | 0.0 |
| 110 | 1 | 1 | 0 | 0 | 0.0 |
| 115 | 1 | 1 | 0 | 0 | 0.0 |
| 120 | 1 | 1 | 0 | 0 | 0.0 |
| 125 | 1 | 1 | 0 | 0 | 0.0 |
| 130 | 1 | 1 | 0 | 0 | 0.0 |

## 2. Remainder recursion (D1, Δ2, δ3–δ5 sub-decomp, N≥67)

- Keys: 16
- D1 sub-coefficient C0 distribution: `{1: 6, 2: 8, 0: 2}`
- Δ2 sub-coefficient distribution: `{2: 4, 1: 9, 0: 3}`
- δ3–δ5 sub-coefficients: `{'delta3': {3: 2, 6: 1, 1: 3, 2: 5, 0: 4, 4: 1}, 'delta4': {0: 13, 2: 1, 1: 2}, 'delta5': {0: 16}}`
- ε/R0² stats (D1 inner remainder): {'mean': 0.5199, 'min': 0.1267, 'max': 0.7898, 'std': 0.1784}
- Inner ε bit-width stats: {'mean': 40.125, 'min': 28.0, 'max': 57.0, 'std': 9.3733}
- D1/R1² stats (baseline): {'mean': 0.4298, 'min': 0.0589, 'max': 0.7744, 'std': 0.1874}

**Interpretation:** ε/R0² variance is comparable to D1/R1² — sub-kangaroo on R0 does **not** yet beat full D1 search at high-N.

## 3. Puzzle-bounded D1 (#135 TRAILING chain)

| C1 | R1 bits | full D1 bits | bounded D1 bits | narrows? |
|----|---------|--------------|-------------------|----------|
| 0 | 45 | 90 | 90 | False |
| 1 | 45 | 90 | 90 | False |
| 2 | 45 | 90 | 90 | False |

## 4. TRAILING lattice (#135, S3=31 fixed)

- Chains checked (partial δ caps): 13,454
- Distinct feasible R2: **2429**
- TRAILING R2=32003 in set: **True**
- Feasible R2 within FUSED ±3%: 1880
- Sample R2: [30339, 30340, 30341, 30342, 30343, 30344, 30345, 30346, 30347, 30348, 30349, 30350]

## 5. GLV split on D1 (N≥105)

- Keys where both GLV halves < 64 bits: **0/6**

## Recommended next tests

1. **Level 8+ anchors** — test S8 = floor(2^((N-1)/6561)) when new keys solve
2. **Full δ5/δ4 enumeration** without caps — rank feasible R2 by FUSED distance
3. **D1 sub-kangaroo** only if inner ε bits shrink on N≥130 holdout
4. **GPU batch** after lattice narrows R2/Δ2/C1 — not before
