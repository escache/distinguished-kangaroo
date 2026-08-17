# Klarner–Rivest growth-rate bounds on C-Theory enumeration

Method: D. A. Klarner and R. L. Rivest, *A Procedure for Improving the Upper Bound for the Number of n-Ominoes*, STAN-CS-72-263 (1972).

## Paper reproduction (self-check)

| Block set | Paper | This implementation |
|-----------|-------|---------------------|
| Eden, Σw = y(1+x)³ | 6.75 | 6.7500 |
| L twigs, Σw = y(1+2x+2x²) | 2+2√2 ≈ 4.8284 | 4.8284 |

Enumerated t(n) for n = 1…7: [1, 2, 6, 19, 63, 216, 760] (t(n)^(1/n) = [1.0, 1.4142, 1.8171, 2.0878, 2.2902, 2.4495, 2.5796]); bound dominates: yes.

Both bounds are obtained from the §3 route: R(z) = Res_s(s^v·P(s, z/s), ∂/∂s), bound = 1/(smallest positive real root).

## Coefficient tower cuts (83 solved keys, N≥1)

Stream = (c1, c2, g3, g4, g5, g6, g7, g8), one symbol per cubic level. Widening the window refines the cut, so the admissible-tuple count is non-increasing (the analogue of the paper's Table 1).

| Window | Blocks/position | Admissible tuples | bits | LOO coverage |
|--------|-----------------|-------------------|------|--------------|
| w=1 | [5, 6, 7, 7, 3, 1, 1, 1] | 4,410 | 12.11 | 92.8% |
| w=2 | [16, 24, 26, 13, 3, 1, 1] | 743 | 9.54 | 79.5% |
| w=3 | [46, 61, 36, 13, 3, 1] | 219 | 7.77 | 33.7% |

No window width keeps every held-out key admissible: coefficient values seen in a single solved key vanish under leave-one-out, so these tight cuts are overfitted and must not be used to prune an unsolved target.

### Margin-widened width-1 cuts

Per level the cut admits [0, max_observed + margin].

| Margin | Alphabet sizes | Admissible tuples | bits | LOO coverage |
|--------|----------------|-------------------|------|--------------|
| +0 | [7, 7, 7, 7, 3, 1, 1, 1] | 7,203 | 12.81 | 96.4% |
| +1 | [8, 8, 8, 8, 4, 2, 2, 2] | 131,072 | 17.0 | 98.8% |
| +2 | [9, 9, 9, 9, 5, 3, 3, 3] | 885,735 | 19.76 | 98.8% |
| +3 | [10, 10, 10, 10, 6, 4, 4, 4] | 3,840,000 | 21.87 | 100.0% |

Tightest LOO-sound cut: margin +3 → 3,840,000 tuples (21.87 bits).

## Key-bit cuts

| Window | θ_w | LOO coverage |
|--------|-----|--------------|
| w=1 | 2.0000 | 100.0% |
| w=2 | 2.0000 | 100.0% |
| w=3 | 2.0000 | 100.0% |
| w=4 | 2.0000 | 100.0% |
| w=5 | 2.0000 | 100.0% |
| w=6 | 2.0000 | 100.0% |

Negative result: every window up to w=6 is fully populated by the 83 solved keys, so θ_w = 2 and the bit-level cut yields no keyspace reduction. Solved puzzle keys carry no local bit-window structure at these widths.

## Target projections

| N | Baseline bits | Bit-model bits | Bits saved | Coefficient-prefix tuples | prefix bits |
|---|---------------|----------------|------------|---------------------------|-------------|
| 135 | 134 | 134.0 | 0.0 | 3,840,000 | 21.87 |
| 140 | 139 | 139.0 | 0.0 | 3,840,000 | 21.87 |

The coefficient-prefix count bounds how many (C₁, C₂, γ₃…γ₈) tuples a Phase-2 export must cover; it is **not** a keyspace reduction, since the tower fixes only the cubic coefficients and leaves every δ remainder free.
