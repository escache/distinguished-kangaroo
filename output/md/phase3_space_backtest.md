# Phase-3 search space backtest — all known keys

**82** solved keys (oracle R1, C1). Wrapped window tested: **[7]**.

## Summary by tier

| Tier | Keys | Bounded reduces space | Wrapped covers (W=7) | Min-W missing | D1 ops bits | Min wrapped ops |
|------|------|----------------------|----------------------|---------------|-------------|-----------------|
| all | 82 | 0 | 27 (32.9%) | 6 | 16.0 | 10.94 |
| N<40 | 39 | 0 | 26 (66.7%) | 0 | 7.53 | 6.02 |
| 40–66 | 27 | 0 | 1 (3.7%) | 0 | 18.6 | 14.32 |
| 67–84 | 6 | 0 | 0 (0.0%) | 0 | 24.74 | 18.85 |
| 85–104 | 4 | 0 | 0 (0.0%) | 0 | 31.68 | 24.16 |
| N≥105 | 6 | 0 | 0 (0.0%) | 6 | 40.1 | None |

## Live wrapped kangaroo (--live)

- Attempted: **27** (span ≤ 2^32, coincurve optional)
- Passed: **0**

## Key findings

1. **puzzle_bounded_d1** never narrows below full `[0, R1²)` for **N≥67** — puzzle range is too wide relative to R1³ scale.
2. **Wrapped CT (W=7)** covers only **~33%** of all keys; high-N keys need **W ≈ O(R1)** (impractical) before ewrap fits in span.
3. **N≥85**: wrapped CT cannot match true D1 cluster at any W ≤ 50,000 — **direct D1 kangaroo** is the correct phase-3 path.
4. Structural laws hold **100%**: D1 < R1², reconstruct, puzzle bounds.

## High-N detail (N≥105)

| N | C1 | D1 bits | Bounded Δbits | Mode(W=7) | Wrapped W=7 | Min W | D1 ops | Min wrap ops |
|---|----|---------|--------------|-----------|-------------|-------|--------|--------------|
| 105 | 1 | 69 | 0 | d1 | ✗ | — | 2^35.9 | — |
| 110 | 0 | 72 | 0 | d1 | ✗ | — | 2^37.64 | — |
| 115 | 0 | 75 | 0 | d1 | ✗ | — | 2^39.26 | — |
| 120 | 1 | 78 | 0 | d1 | ✗ | — | 2^40.88 | — |
| 125 | 0 | 83 | 0 | d1 | ✗ | — | 2^42.66 | — |
| 130 | 2 | 86 | 0 | d1 | ✗ | — | 2^44.29 | — |

## Wrapped CT misses (N≥67, W=7)

- N=67: min_window=930, d1_ops≈2^23.34
- N=68: min_window=634, d1_ops≈2^23.58
- N=69: min_window=1084, d1_ops≈2^23.73
- N=70: min_window=1506, d1_ops≈2^24.3
- N=75: min_window=1286, d1_ops≈2^25.81
- N=80: min_window=3398, d1_ops≈2^27.68
- N=85: min_window=6696, d1_ops≈2^29.1
- N=90: min_window=12938, d1_ops≈2^30.89
- N=95: min_window=19687, d1_ops≈2^32.51
- N=100: min_window=42181, d1_ops≈2^34.21
- N=105: min_window=>50k, d1_ops≈2^35.9
- N=110: min_window=>50k, d1_ops≈2^37.64
- N=115: min_window=>50k, d1_ops≈2^39.26
- N=120: min_window=>50k, d1_ops≈2^40.88
- N=125: min_window=>50k, d1_ops≈2^42.66
- … and 1 more
