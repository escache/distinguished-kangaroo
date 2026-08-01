# Deeper C-Theory decomposition backtest

> **Tier I** = 82 solved private keys + puzzle-range constraints.
> **Tier II** = TRAILING metadata (optional, unverified as k135).

## Tier I — Anchor tower (S3..S8)

- Keys tested: **82**
- S3 = floor(2^((N-1)/3^3)): **81/82** exact
- S4 = floor(2^((N-1)/3^4)): **82/82** exact
- S5 = floor(2^((N-1)/3^5)): **82/82** exact
- S6 = floor(2^((N-1)/3^6)): **82/82** exact
- S7 = floor(2^((N-1)/3^7)): **82/82** exact
- S8 = floor(2^((N-1)/3^8)): **82/82** exact
- Misses: ['N=63 L3: got=5 formula=4']

## Tier I — #135 deterministic anchors (no TRAILING)

- Anchors: `{'S3': 31, 'S4': 3, 'S5': 1, 'S6': 1, 'S7': 1, 'S8': 1}`
- γ5 deterministic: **2**, δ5=0
- γ4 bands: [0], γ3 bands: [2, 1, 3]
- FUSED R₂: **31,341.48**

## Tier I — Remainder recursion (solved keys N≥67)

- Keys: 16
- D1 sub-C0: `{1: 6, 2: 8, 0: 2}` | Δ2 sub-C0: `{2: 4, 1: 9, 0: 3}`
- δ3–δ5 sub-C0: `{'delta3': {3: 2, 6: 1, 1: 3, 2: 5, 0: 4, 4: 1}, 'delta4': {0: 13, 2: 1, 1: 2}, 'delta5': {0: 16}}`
- ε/R0²: {'mean': 0.5199, 'min': 0.1267, 'max': 0.7898, 'std': 0.1784} | D1/R1²: {'mean': 0.4298, 'min': 0.0589, 'max': 0.7744, 'std': 0.1874}
- Inner ε bits: {'mean': 40.125, 'min': 28.0, 'max': 57.0, 'std': 9.3733}

**Result:** ε/R0² variance ≈ D1/R1² — sub-kangaroo on R0 does not beat full D1 at high-N.

## Tier I — Puzzle-bounded D1 (#135, FUSED R₂ chain)

| C2 | Δ2 | C1 | R1 bits | full D1 | bounded D1 | narrows? |
|----|-----|-----|---------|---------|------------|----------|
| 0 | 0 | 0 | 45 | 90b | 90b | False |
| 0 | 0 | 1 | 45 | 90b | 90b | False |
| 0 | 0 | 2 | 45 | 90b | 90b | False |
| 1 | 0 | 0 | 45 | 90b | 90b | False |
| 1 | 0 | 1 | 45 | 90b | 90b | False |
| 1 | 0 | 2 | 45 | 90b | 90b | False |
| 2 | 0 | 0 | 45 | 90b | 90b | False |
| 2 | 0 | 1 | 45 | 90b | 90b | False |
| 2 | 0 | 2 | 45 | 90b | 90b | False |

## Tier I — Feasible R₂ lattice (#135, S3=31 fixed)

- Distinct feasible R₂: **2,429**
- R₂ range: [30339, 32767]
- Within FUSED ±1% / ±3% / ±5%: 626 / 1880 / 2429
- Top 12 FUSED-ranked: [{'rank': 1, 'r2': 31341, 'fused_distance': 0.4827624062927498, 'fused_distance_pct': 0.0015}, {'rank': 2, 'r2': 31342, 'fused_distance': 0.5172375937072502, 'fused_distance_pct': 0.0017}, {'rank': 3, 'r2': 31340, 'fused_distance': 1.4827624062927498, 'fused_distance_pct': 0.0047}, {'rank': 4, 'r2': 31343, 'fused_distance': 1.5172375937072502, 'fused_distance_pct': 0.0048}, {'rank': 5, 'r2': 31339, 'fused_distance': 2.48276240629275, 'fused_distance_pct': 0.0079}, {'rank': 6, 'r2': 31344, 'fused_distance': 2.51723759370725, 'fused_distance_pct': 0.008}, {'rank': 7, 'r2': 31338, 'fused_distance': 3.48276240629275, 'fused_distance_pct': 0.0111}, {'rank': 8, 'r2': 31345, 'fused_distance': 3.51723759370725, 'fused_distance_pct': 0.0112}, {'rank': 9, 'r2': 31337, 'fused_distance': 4.48276240629275, 'fused_distance_pct': 0.0143}, {'rank': 10, 'r2': 31346, 'fused_distance': 4.51723759370725, 'fused_distance_pct': 0.0144}, {'rank': 11, 'r2': 31336, 'fused_distance': 5.48276240629275, 'fused_distance_pct': 0.0175}, {'rank': 12, 'r2': 31347, 'fused_distance': 5.51723759370725, 'fused_distance_pct': 0.0176}]
- TRAILING R₂=32,003 at rank **1324** (+2.11% from FUSED) — not search priority #1
- Search order: FUSED distance ascending (see export_p135_r2_ranked.py)

## Tier I — GLV split on D1 (N≥105 solved keys)

- Both halves < 64 bits: **0/6**

## Tier II — TRAILING_138 metadata (optional, NOT k135)

- Hex: `0x677c41c59a37363851bba21a2db1a8eb95`
- In #135 range: **True** | Is k135: **False**
- If decomposed as key: R₂=32,003, C₂=0, Δ₂=55,703,163, C₁=2
- vs FUSED R₂: **+2.11%**
- Levels 6–8: `{'S6': 1, 'S7': 1, 'S8': 1}`
- ⚠ Decomposition is exact for THIS integer; does not prove k135 structure

## Recommended next steps (Tier I only)

1. **Level 9+ anchors** when new puzzles solve (divisor 3^9 = 19683)
2. **Rank feasible R₂ lattice** by FUSED distance — search ordered list, not TRAILING-first
3. **GPU slots** from lattice ∩ ±3% FUSED window (~1,880 R₂ candidates)
4. **Do not** treat TRAILING decomposition as ground truth for #135 structure
