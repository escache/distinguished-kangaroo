# Held-out R2 vs interval-midpoint baseline — 2026-09-08

Command: `python3 scripts/heldout_r2_vs_midpoint.py`. Raw numbers: `output/heldout_r2_vs_midpoint.json`.

R2 is the integer ninth root of the solution scalar (`floor(cbrt(cbrt(k)))`). An inclusive R2 band `[lo, hi]` covers the exact key interval `[lo^9, (hi+1)^9-1]`, intersected with the puzzle range.

The midpoint baseline uses no solved keys: ninth root of `(range_min + range_max) // 2`. The ninth-root method is the existing FUSED predictor. `fused_past_only` refits the global log2(R2) regression on solved N≥67 with number strictly below the target (local regression and gap terms already look only backward). `fused_loo` drops only the target, so later solved keys can still leak.

## Does the ninth-root method beat the midpoint?

On the nine solved puzzles #95–#135, at the same ±2% R2 tolerance:

| Predictor | ±2% hits | Mean \|R2 err\| | Max \|R2 err\| | Mean scalar mass | Beats midpoint (smaller \|err\|) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interval midpoint ninth root | **9/9** | 1.07% | 1.82% (#125) | 0.542 | — |
| FUSED, past-only | 7/9 | 0.91% | 2.42% (#110) | 0.520 | 4/9 |
| FUSED, leave-one-out | 9/9 | 0.75% | 1.78% | 0.541 | 6/9 |
| FUSED, production (fit through #135) | 9/9 | 0.71% | 1.68% | 0.543 | 6/9 |
| Geometric range floor `2^((N-1)/9)` | 0/9 | 4.54% | 6.15% | 0.195 | 0/9 |

Past-only FUSED misses **#110** (−2.42%) and **#125** (−1.97%). The midpoint still hits both. Mean absolute R2 error is slightly better for past-only FUSED, but that does not translate into better coverage or a majority of per-puzzle wins.

Leave-one-out and production 9/9 scores reuse later keys (or the #135-fitted linreg). They are not a chronological held-out test.

Uniform expected hits for the midpoint ±2% windows is 4.87 of 9. Observing 9/9 is the same “keys sit near mid-range R2” fact already noted; FUSED production expected hits are 4.89 with the same 9/9, so the extra machinery does not buy a distinct coverage advantage.

## How wide is the interval after converting back?

Because `k ~ R2^9`, a ±2% R2 band is not a ±2% key band. Intersected with `[2^{N-1}, 2^N)` it covers about **half the puzzle range**.

| N | Midpoint scalar mass | Past-only FUSED scalar mass | Remaining puzzle bits | Midpoint interval bits |
| ---: | ---: | ---: | ---: | ---: |
| 95 | 0.548 | 0.464 | 94 | 93.13 |
| 110 | 0.541 | 0.487 (miss) | 109 | 108.11 |
| 125 | 0.541 | 0.535 (miss) | 124 | 123.11 |
| 135 | 0.542 | 0.591 | 134 | 133.12 |
| 140 (unsolved) | 0.542 | 0.589 | 139 | 138.12 |

For #140 the past-only FUSED ±2% window is R2 ∈ [46330, 48220] (1891 integers) and covers **58.9%** of `[2^139, 2^140)`. Kangaroo work on that window is only about 0.4 bits cheaper than the full range (`√0.59 ≈ 0.77`).

The full feasible R2 span for these puzzles is only ~7.7% wide. A ±2% band around a central predictor therefore cannot be a small slice of the original scalar range.

## Implication

Held-out, the ninth-root FUSED predictor does not beat the interval-midpoint baseline on coverage. Even when it hits, mapping the ±2% R2 band back to `k` leaves roughly half the puzzle interval. That is not an operational search cut.
