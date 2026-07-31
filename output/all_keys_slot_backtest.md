# Per-key slot backtest — all known keys

Keys: **83** (N≥1). High-N focus: **7** keys (N≥105).

## Full-population statistics (every known key)

With **83** known keys there is far more power to detect structure than the 7 high-N keys alone. Each normalized slot coordinate is tested for uniformity (KS / chi-square), drift with N, and serial correlation (does one key predict the next).

### Continuous coordinates — KS vs Uniform(0,1)

| Coordinate | n | KS stat | 5% crit | corr(N) | serial | verdict |
|------------|---|---------|---------|---------|--------|---------|
| key position u | 83 | 0.0747 | 0.1493 | +0.116 | +0.024 | uniform |
| Δ2/R2² | 83 | 0.2345 | 0.1493 | +0.339 | +0.147 | **flags non-uniform** |
| Δ2 pos-in-feasible | 82 | 0.2039 | 0.1502 | +0.328 | +0.138 | **flags non-uniform** |
| D1/R1² | 83 | 0.0834 | 0.1493 | +0.151 | +0.194 | uniform |

### Discrete coordinates — chi-square vs uniform {0,1,2} (2 df, crit 5.99)

| Coordinate | n | chi² | verdict |
|------------|---|------|---------|
| C1 | 81 | 0.52 | uniform |
| C2 | 76 | 3.97 | uniform |
| γ3 | 63 | 0.38 | uniform |

### The flags, explained (both are artifacts, not signal)

Two Δ2 coordinates flag non-uniform when pooled across all N. Neither is exploitable:

1. **`Δ2/R2²` (KS above critical, corr(N) ≈ +0.34)** — a deterministic consequence of the cube-root decomposition applied across wildly different scales, not a property of any single key.
2. **`Δ2 position in feasible interval`** — flags only because low-N keys have tiny feasible intervals (a few integer Δ2 values), so 'position' is heavily quantized and clusters. That is a small-sample discretization artifact, not structure in the key.

The honest test is the variance in Δ2 position that knowing N can actually remove, measured on keys with a **large** feasible interval (≥10 bits, 38 keys) where quantization is negligible:

- N-regression removes **2.7%** of Δ2-position variance (vs 10.8% when the quantized low-N keys are included). The conditional spread stays essentially uniform.
- At #140 a ±2σ window built from this drift is *wider* than the feasible Δ2 interval itself — it points a kangaroo at ~2^31 candidates, i.e. nothing is narrowed.

C1, C2, and γ3 are all uniform over {0,1,2} even with the full 83-key sample.

Each row is the true **slot** for a solved key: the exact `(R2, C2, Δ2, C1, D1)` plus the anchors `(S3, γ3, δ3)`. The `frac`/`pos`/`ratio` columns are the *normalized slot data* we compare across keys to look for a predictable pattern.

## Full slot table (N≥105)

| N | R2 | C2 | Δ2 | C1 | S3 | γ3 | δ3 | D1/R1² |
|---|----|----|----|----|----|----|----|--------|
| 105 | 3,132 | 2 | 9,797,249 | 1 | 14 | 1 | 192 | 0.3955 |
| 110 | 4,686 | 1 | 2,051,884 | 0 | 16 | 2 | 78 | 0.3930 |
| 115 | 6,809 | 0 | 15,901,429 | 0 | 18 | 3 | 5 | 0.3167 |
| 120 | 9,906 | 2 | 96,922,144 | 1 | 21 | 1 | 204 | 0.3184 |
| 125 | 14,965 | 0 | 207,929,262 | 0 | 24 | 1 | 565 | 0.7744 |
| 130 | 21,782 | 0 | 315,028,338 | 2 | 27 | 2 | 641 | 0.6959 |
| 135 | 32,207 | 0 | 108,621,913 | 0 | 31 | 2 | 494 | 0.9817 |

## Normalized slot data (is any of it predictable?)

| N | u_key | R2 lattice-frac | R2 FUSED rank% | Δ2/R2² | Δ2 pos-in-feasible | Δ2 feas bits |
|---|-------|-----------------|----------------|--------|--------------------|--------------|
| 105 | 0.434 | 0.506 | 28.2% | 0.9988 | 0.999 | 23.2 |
| 110 | 0.680 | 0.739 | 74.2% | 0.0934 | 0.093 | 24.4 |
| 115 | 0.515 | 0.590 | 0.2% | 0.3430 | 0.343 | 25.5 |
| 120 | 0.383 | 0.457 | 11.1% | 0.9877 | 0.988 | 26.6 |
| 125 | 0.770 | 0.818 | 58.2% | 0.9285 | 0.928 | 27.7 |
| 130 | 0.622 | 0.689 | 8.2% | 0.6640 | 0.664 | 28.8 |
| 135 | 0.712 | 0.769 | 71.3% | 0.1047 | 0.105 | 29.9 |

## Honest leave-one-out (LOO) — hold out each key's own data

For Δ2 we rebuild the ratio hint list **without** the held-out key, then take the **oracle-nearest** surviving neighbor ratio (best case — blind you do not know which of the 6 neighbors is closest). `abs_err_frac` = distance from the true Δ2 to that nearest neighbor's predicted point, as a fraction of the feasible Δ2 interval. Even 9% of a 2^30 interval is ~2^26 values — a kangaroo slot needs a *point*, so this is not a usable point predictor.

| N | own Δ2/R2² | nearest LOO neighbor err | remaining Δ2 scan (frac of feasible) |
|---|------------|--------------------------|--------------------------------------|
| 105 | 0.9988 | 0.0111 | 0.011 |
| 110 | 0.0934 | 0.0113 | 0.011 |
| 115 | 0.3430 | 0.2383 | 0.238 |
| 120 | 0.9877 | 0.0111 | 0.011 |
| 125 | 0.9285 | 0.0592 | 0.059 |
| 130 | 0.6640 | 0.2645 | 0.265 |
| 135 | 0.1047 | 0.0113 | 0.011 |

## Verdict — what the slot data shows

- **R2 (FUSED ordering):** mean true-R2 rank = **35.9%** of the lattice. 50% = worthless ordering. No trend with N.
- **Δ2 position in feasible interval:** 1.00, 0.09, 0.34, 0.99, 0.93, 0.66, 0.10 — scattered across [0,1], no pattern.
- **D1/R1² ratio:** 0.40, 0.39, 0.32, 0.32, 0.77, 0.70, 0.98 — the calibration band `high_n_minmax` spans this, but only as a width cut, not a point predictor.
- **Δ2 blind (LOO):** even the oracle-nearest held-out neighbor is off by **9%** of the feasible Δ2 interval on average (~2^26 values at N≥135) — and blind you cannot pick that neighbor. The in-sample '100% top-16' from the old pipeline is pure leakage: the 7-entry ratio list contains each key's own ratio.

### Bottom line

Every normalized slot coordinate (R2 rank, Δ2 position, C1, C2, γ3) is consistent with the key being uniform-random in its range. The decomposition **organizes** the search (removes infeasible regions) but does not make any coordinate **predictable** out-of-sample. The only honest reductions are structural: feasible R2 lattice, C2=0 at N≥130, and the ~54% D1 width band — all already in the pipeline.
