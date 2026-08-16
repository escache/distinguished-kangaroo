# Audit — "C-Theory pinpoints puzzle #71"

Range `[2^70, 2^71)` = 1,180,591,620,717,411,303,424 keys. No on-chain pubkey, so every
candidate costs a scalar multiplication plus HASH160.

## 1. Reproducible parts (the arithmetic checks out)

- `fused_r2(71)` = **229.9156**, window (+/-1%) = **[227, 231]**.
- `0x638702fccbccba9070` decomposes to R2=230, C2=1, D2=24968, R1=12244868, C1=0, D1=48879394302000 — matching the transcript exactly.
- So the *encoding* is right. What follows is what it does not buy you.

## 2. The decomposition is a bijection, not a reduction

`k = R1^3 + C1*R1^2 + D1` with `R1 = floor(k^(1/3))` and `D1 < R1^2` is a
change of coordinates. Conditioning on R2 partitions the range; it does not
shrink it. Exact counts over `[2^70, 2^71)`:

| Conditioning | Keys remaining | log2 | Fraction of range |
|---|---|---|---|
| R2 exactly 230 (oracle) | 71,718,140,380,041,394,471 | 65.96 | 0.061 |
| R2 in [227, 231] | 346,700,798,398,296,534,845 | 68.23 | 0.294 |
| nothing | 1,180,591,620,717,411,303,424 | 70.00 | 1.000 |

A *perfect* R2 oracle is worth 4.0 bits.
The claimed `R1 x R2 = 2,816,319,640` (2^31.4)
understates the real conditioned space by ~2^35.
At 1e+08 keys/s that is 22,742 GPU-years, not the
28 seconds the transcript predicts.

## 3. The remainders carry no predictive signal

Across 17 solved puzzles with N >= 67:

- `D2/R2^2`: mean 0.533, stdev 0.347, min 0.085, max 0.999
- `D1/R1^2`: mean 0.462, stdev 0.230, min 0.059, max 0.982

Both are consistent with uniform on [0,1) (uniform mean 0.5, stdev 0.289) and
show no trend in N. Plugging the mean ratio in is therefore a guess at the
midpoint of a flat distribution, and the "+/-1 sigma / 2 sigma" bands are not
confidence intervals over the key.

## 4. Backtest of the central-key recipe on solved keys

Same recipe (mean-ratio fills), applied to puzzles whose answer we know:

| N | err bits (FUSED R2) | err bits (oracle R2) | range bits | err / range (oracle) |
|---|---|---|---|---|
| 67 | 64.9 | 61.1 | 66 | 0.034 |
| 68 | 63.8 | 62.0 | 67 | 0.031 |
| 69 | 66.7 | 61.4 | 68 | 0.010 |
| 70 | 67.6 | 63.1 | 69 | 0.016 |
| 75 | 71.9 | 65.1 | 74 | 0.002 |
| 80 | 77.7 | 71.2 | 79 | 0.005 |
| 85 | 82.5 | 75.5 | 84 | 0.003 |
| 90 | 83.8 | 79.3 | 89 | 0.001 |
| 95 | 90.6 | 84.8 | 94 | 0.002 |
| 100 | 90.2 | 90.2 | 99 | 0.002 |
| 105 | 99.0 | 95.1 | 104 | 0.002 |
| 110 | 106.9 | 97.7 | 109 | 0.000 |
| 115 | 109.2 | 103.6 | 114 | 0.001 |
| 120 | 116.6 | 108.4 | 119 | 0.001 |
| 125 | 121.9 | 111.7 | 124 | 0.000 |
| 130 | 122.8 | 116.6 | 129 | 0.000 |
| 135 | 130.0 | 121.8 | 134 | 0.000 |

Median miss with a *perfect* R2 oracle is 0.2% of the range.
Scaled to #71 that is ~2.47e+18 keys (2^61) between
the 'central key' and the answer — ~784
GPU-years of sweeping just to cover the expected offset. The point prediction
is not actionable at any band width.

## 5. What is actually true for #71

- No pubkey means no kangaroo, no BSGS, no rho: every method needs the point.
- The honest cost is ~2^70 address checks, matching
  `research/ctheory/analyze_ctheory_puzzle71.py`, whose report already says so.
- C-Theory's usable role on #71 is slot *ordering* (Tier II), not space
  reduction. A 2^31 candidate count is ~2^35 short of the R2-conditioned
  space and ~2^39 short of the honest 2^70 total.
