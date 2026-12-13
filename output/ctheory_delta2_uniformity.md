# Δ2/R2² uniformity and honest high-N accounting

> Generated from `kangaroo_solver.puzzle_db.load_puzzles()` and `decompose_full()`; predictor errors and cost figures are computed from repository code.

## Δ2/R2² distribution across solved keys

| N | R2 | C2 | Δ2 | Δ2/R2² |
|---:|---:|---:|---:|---:|
| 60 | 101 | 1 | 2,625 | 0.2573 |
| 61 | 104 | 0 | 651 | 0.0602 |
| 62 | 116 | 1 | 834 | 0.0620 |
| 63 | 127 | 1 | 15,050 | 0.9331 |
| 64 | 137 | 2 | 2,091 | 0.1114 |
| 65 | 146 | 0 | 14,596 | 0.6847 |
| 66 | 153 | 0 | 10,437 | 0.4459 |
| 67 | 172 | 0 | 11,628 | 0.3931 |
| 68 | 182 | 0 | 7,312 | 0.2207 |
| 69 | 188 | 0 | 29,323 | 0.8296 |
| 70 | 214 | 2 | 8,533 | 0.1863 |
| 75 | 304 | 1 | 60,220 | 0.6516 |
| 80 | 469 | 1 | 18,726 | 0.0851 |
| 85 | 651 | 0 | 392,915 | 0.9271 |
| 90 | 984 | 1 | 180,490 | 0.1864 |
| 95 | 1,433 | 0 | 1,726,485 | 0.8408 |
| 100 | 2,120 | 2 | 2,775,409 | 0.6175 |
| 105 | 3,132 | 2 | 9,797,249 | 0.9988 |
| 110 | 4,686 | 1 | 2,051,884 | 0.0934 |
| 115 | 6,809 | 0 | 15,901,429 | 0.3430 |
| 120 | 9,906 | 2 | 96,922,144 | 0.9877 |
| 125 | 14,965 | 0 | 207,929,262 | 0.9285 |
| 130 | 21,782 | 0 | 315,028,338 | 0.6640 |
| 135 | 32,207 | 0 | 108,621,913 | 0.1047 |

For the 24 solved keys with N≥60: mean **0.484**, population standard deviation **0.339**, minimum **0.060**, maximum **0.999**, Pearson correlation with N **0.255**, and lag-1 autocorrelation in ascending-N order **-0.275**. Uniform[0,1] has standard deviation **0.289**. The observed spread, weak N correlation, and lack of sequential autocorrelation are statistically indistinguishable from uniform on [0,R2²) at this sample size.

## LOO predictor accuracy

The #135 row is excluded from this held-out table because its ratio-from-#135 value is necessarily in-sample.

| N | true Δ2 | gap5 pred | gap5 err (% of R2²) | ratio_from_135 pred | err (% of R2²) |
|---:|---:|---:|---:|---:|---:|
| 90 | 180,490 | 897,690 | 74.1% | 101,392 | 8.2% |
| 95 | 1,726,485 | 382,785 | 65.4% | 215,035 | 73.6% |
| 100 | 2,775,409 | 3,778,697 | 22.3% | 470,639 | 51.3% |
| 105 | 9,797,249 | 6,057,574 | 38.1% | 1,027,212 | 89.4% |
| 110 | 2,051,884 | 21,931,342 | 90.5% | 2,299,436 | 1.1% |
| 115 | 15,901,429 | 4,332,263 | 25.0% | 4,854,936 | 23.8% |
| 120 | 96,922,144 | 33,656,281 | 64.5% | 10,275,750 | 88.3% |
| 125 | 207,929,262 | 221,197,292 | 5.9% | 23,451,484 | 82.4% |
| 130 | 315,028,338 | 440,511,932 | 26.4% | 49,683,525 | 55.9% |

The gap-5 and ratio-from-#135 predictors miss the held-out Δ2 by broad fractions of R2² (roughly 1–90% in this sample); neither provides a reliable reduction of the Δ2 search domain. They are long-shot point bets, not predictors with calibrated coverage.

## Coverage & honest odds for #140

For the computed FUSED center R2=47,495, the Δ2 span is R2² = **2,255,775,025 ≈ 2^31.07**. An 85-hint budget covers **3.77e-08** of the span, or about **1 in 26,538,529.7** conditional on the correct R2. A five-hint budget covers **2.22e-09** (about **1 in 451,155,005.0**).

The current strategic-slot cost for one FUSED R2 is **260.4 GPU-hours across 87 computed slots**. Using the requested W1 approximation of W1 GPU-hours / 85, one slot is approximately **3.063 GPU-hours**; fully covering Δ2 for one R2 would therefore cost approximately **6,910,005,137 GPU-hours**.

## Baseline comparison

A plain interval Pollard kangaroo over the #140 range costs **2^70.56 ops** and approximately **34,452,243 GPU-hours** at 14e9 ops/GPU-second: this is the honest floor. If Δ2 is enumerated rather than predicted, naive C-Theory work is approximately lattice(3571) × R2² × 2^49 ≈ **2^91.9 ops**, worse than plain kangaroo. Discrete strategic-Δ2 slots are therefore long-shot bets on the key having predicted structure, not a search-space reduction; solved keys show Δ2/R2² behaving uniformly.
