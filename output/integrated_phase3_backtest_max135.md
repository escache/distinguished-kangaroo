# Integrated Phase-1 R2 + Phase-3 Backtest (Sophisticated Decomposition)

**14** solved keys analyzed.
R2 tolerance: **±4%**

## Summary

- True R2 in FUSED ±4% window: **11/14** (78.6%)
- Phase-3 wrapped CT possible (mode): **2/14**
- Wrapped ewrap covers at W=7: **0/14**
- Mean best R2 (true/FUSED): **1.0203** (|err| from 1.0: 0.0230)

## High-N puzzles (N ≥ 67) — with R2 slots

| N | R1 (bits) | D1 bits | Bounded reduction | Phase3 Mode | Wrapped W=7 | R2 slots | Best R2 |
|---|-----------|---------|-------------------|-------------|-------------|----------|-----------|
| 67 | 23 | 44 | 100.0% | wrapped_CT_possible | ✗ | 13 | 1.048031 |
| 70 | 24 | 46 | 100.0% | wrapped_CT_possible | ✗ | 17 | 1.034516 |
| 80 | 27 | 52 | 100.0% | d1_kangaroo | ✗ | 35 | 1.048148 |
| 85 | 29 | 56 | 100.0% | d1_kangaroo | ✗ | 53 | 0.989221 |
| 90 | 30 | 59 | 100.0% | d1_kangaroo | ✗ | 75 | 1.039655 |
| 95 | 32 | 62 | 100.0% | d1_kangaroo | ✗ | 115 | 0.991839 |
| 100 | 34 | 66 | 100.0% | d1_kangaroo | ✗ | 165 | 1.027316 |
| 105 | 35 | 69 | 100.0% | d1_kangaroo | ✗ | 247 | 1.010891 |
| 110 | 37 | 72 | 100.0% | d1_kangaroo | ✗ | 361 | 1.037702 |
| 115 | 39 | 75 | 100.0% | d1_kangaroo | ✗ | 545 | 0.999995 |
| 120 | 40 | 78 | 100.0% | d1_kangaroo | ✗ | 789 | 1.004284 |
| 125 | 42 | 83 | 100.0% | d1_kangaroo | ✗ | 1171 | 1.022367 |
| 130 | 44 | 86 | 100.0% | d1_kangaroo | ✗ | 1737 | 1.003122 |
| 135 | 45 | 90 | 100.0% | d1_kangaroo | ✗ | 2507 | 1.027616 |

## Column definitions

- **R1 (bits) / D1 bits**: actual `decompose_full()` bit lengths (oracle R1, C1).
- **Bounded reduction**: % of full `[0, R1²)` retained after puzzle-range clip (100% = no narrowing for N≥67).
- **Phase3 Mode**: `wrapped_CT_possible` when span-based cluster search applies; `d1_kangaroo` when direct D1 search is required.
- **Wrapped W=7**: whether ∃ r ∈ [R1±W] with ewrap = k − base_wrap(r) in span.
- **R2 slots**: integer count in FUSED ±4% window (`r2_search_window`).
- **Best R2**: true R2 / FUSED R2 (1.0 = perfect Phase-1 prediction).

## Interpretation

1. **Phase-1** FUSED R2 lands within ±4% on most VERIFIED keys; use ±4–5% for hunt tiers.
2. **puzzle_bounded_d1** retains 100% of D1 space for N≥67 — puzzle range is too wide.
3. **Wrapped CT at W=7** rarely covers true ewrap for N≥67; min-W often exceeds 50k.
4. **N≥80** switches to `d1_kangaroo` — direct D1 Pollard kangaroo is the honest phase-3 path.
