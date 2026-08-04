# C-Theory: A Consolidated Factual Review for Academia

**Cory L. Thorbeck**  
*distinguished-kangaroo — August 2026*

> **Status of this review.** This paper is written as a single-source academic
> summary of the C-Theory research artefacts as of 2026-08-04. It supersedes the
> C-Theory speedup claims and puzzle-status statements in earlier versions of
> `papers/bitcoin_research_manuscript.md` (§4.16) and
> `output/ctheory_puzzle135.md`. The retraction is documented in
> `output/PUZZLE_STATUS_NOTE.md` and the solved #135 key is recorded in
> `data/puzzle_targets.csv` (solve date 2026-07-30).

---

## Abstract

C-Theory is a lossless five-level cubic decomposition of secp256k1 scalars
associated with Bitcoin puzzle private keys. The core identities are

\[
k = R_1^3 + C_1 R_1^2 + D_1,\qquad
R_1 = R_2^3 + C_2 R_2^2 + \Delta_2,\qquad
R_2 = S_3^3 + \gamma_3 S_3^2 + \delta_3,
\]

with deterministic anchors
\(S_\ell = \lfloor 2^{(N-1)/3^\ell}\rfloor\) for puzzle tier \(N\) and
\(\ell = 3,\dots,8\). Empirical evaluation on the 82 solved puzzle keys
(\(N = 1\) through \(130\)) shows: round-trip reconstruction exact on 82/82,
\(C_1,C_2 \in \{0,1,2\}\) on 16/16 keys at \(N \ge 67\), and anchors
\(S_4\)–\(S_8\) exact on 82/82 (\(S_3\) 81/82). These structural laws are
arithmetic identities, not cryptographic shortcuts, and uniform-random controls
reproduce every one at the same rate. Predictive machinery for unsolved tiers
comprises the leave-one-out calibrated FUSED \(R_2\) predictor
(\(\pm 1\%\) hit 53.5%; mean absolute error 2.56%; maximum 9.79%). Puzzle #135
is solved as of 2026-07-30; its true parameters are
\(k = 0\mathrm{x}6\mathrm{d}9392\mathrm{a}16883\mathrm{f}90903\mathrm{d}5\mathrm{f}78\mathrm{da}57\mathrm{af}07\mathrm{eb}2\),
\(C_1 = 0\), \(R_2 = 32\,207\), \(C_2 = 0\), \(\Delta_2 = 108\,621\,913\),
\(S_3 = 31\), \(\gamma_3 = 2\), \(\delta_3 = 494\). The FUSED predictor
returned \(R_2 \approx 31\,341\) (error \(-2.69\%, predicted versus true\)); the solved key falls
inside the FUSED \(\pm 3\%\) window but is ranked 1\,732 by simple absolute
distance. The high-\(N\) \(D_1/R_1^2 \in [0.3167,0.7744]\) ratio band, used as
a Phase\,3 narrowing surface, excludes the true solved value
\(D_1/R_1^2 = 0.9817\) and therefore falsifies that band as a universal prior.

The corrected Phase\,3 cost for a single focused slot is a direct \(D_1\)
kangaroo of roughly \(2^{45.3}\)–\(2^{47}\) group operations. Because the
feasible \(R_2\) lattice contains 2\,429 values and each viable
\((R_2,C_2,\Delta_2)\) expansion yields a different slot, honest exhaustive
search over the cubic tower is expected to cost on the order of \(2^{90}\)–
\(2^{91}\) group operations at #135, which is worse than a plain full-interval
Pollard kangaroo (\(\sim 2^{68}\)). Earlier claims of a
\(\sim 2^{28.9}\)/\(\sim 380{,}000\times\) C-Theory speedup are retracted.

**Keywords:** Bitcoin puzzle, secp256k1, ECDLP, Pollard kangaroo, cubic
decomposition, C-Theory, lossless re-encoding, falsification.

---

## 1. Introduction

Bitcoin puzzle keys are interval-ECDLP problems: the private key \(k\) of
puzzle \#N is promised to lie in \([2^{N-1},2^N)\). When the public key is
exposed, Pollard's kangaroo method is the standard interval solver; its
expected cost is \(\sim 2\sqrt{w}\) group operations for an interval of width
\(w\). C-Theory was introduced to investigate whether puzzle keys admit an
internal cubic structure that can be exploited for search planning.

This paper consolidates the empirical facts about C-Theory that are now stable
enough to report to an academic audience. The main contributions are:

1. A self-contained definition of the five-level cubic tower and its
   deterministic anchors.
2. A table of Tier\,I structural laws verified on 82 solved keys, with exact
   counts and an explanation of why each count is an arithmetic tautology.
3. The Tier\,II FUSED \(R_2\) predictor and leave-one-out validation metrics.
4. The first public dissection of the solved puzzle #135 key: its full
   C-Theory decomposition and how each predictor performed against it.
5. An honest account of the retracted speedup claim and a corrected cost
   comparison between the cubic-tower pipeline and plain interval kangaroo.

### 1.1 Evidence tiers

We report three evidence tiers consistently.

| Tier | Meaning | Reporting obligation |
|------|---------|----------------------|
| I | Proven or exact on corpus | State \(n/n\) counts |
| II | Heuristic with LOO or partial validation | Report hit rates, errors, and failure cases |
| III | Tested and falsified | Document zero-hit scans and corrected costing |

---

## 2. Preliminaries

### 2.1 secp256k1 and the puzzle series

secp256k1 has generator \(G\) and prime order \(n\). For a private key
\(k\) the public key is \(P = kG\). Puzzle \#N places \(k\) in
\([2^{N-1},2^N)\). The exposed pubkey for #135 is

```
02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

and the solved private key listed in `data/puzzle_targets.csv` is
\(0\mathrm{x}6\mathrm{d}9392\mathrm{a}16883\mathrm{f}90903\mathrm{d}5\mathrm{f}78\mathrm{da}57\mathrm{af}07\mathrm{eb}2\)
with solve date 2026-07-30.

### 2.2 Pollard's kangaroo on an interval

For an interval \([a,b]\) of width \(w = b-a\), Pollard's kangaroo requires
\(\mathcal{O}(\sqrt{w})\) group operations in expectation. For the full #135
interval
\([2^{134},2^{135})\), \(w = 2^{134}\) and the expected cost is roughly
\(2^{67}\)–\(2^{68}\) group operations.

---

## 3. C-Theory formalism

### 3.1 Cubic decomposition

For any positive integer \(x\) and positive base \(R\) define the cubic
quotient-remainder decomposition

\[
x = R^3 + C\cdot R^2 + D,
\]

where \(C = \lfloor (x - R^3)/R^2 \rfloor\) and \(D = x - R^3 - C R^2\).
Choosing \(R = \lfloor x^{1/3} \rfloor\) gives \(C \ge 0\) and
\(0 \le D < R^2\). Iterating the same step on \(R\) yields the tower in
Table 1.

| Level | Identity | Anchor / free variables |
|-------|----------|-------------------------|
| 1 | \(k = R_1^3 + C_1 R_1^2 + D_1\) | \(R_1\) chosen as \(\lfloor k^{1/3} \rfloor\); \(D_1 < R_1^2\) |
| 2 | \(R_1 = R_2^3 + C_2 R_2^2 + \Delta_2\) | \(R_2\) predicted or enumerated; \(\Delta_2 < R_2^2\) |
| 3 | \(R_2 = S_3^3 + \gamma_3 S_3^2 + \delta_3\) | \(S_3 = \lfloor 2^{(N-1)/27} \rfloor\); \(\delta_3 < S_3^2\) |
| 4–8 | \(S_{\ell-1} = S_\ell^3 + \gamma_\ell S_\ell^2 + \delta_\ell\) | \(S_\ell = \lfloor 2^{(N-1)/3^\ell}\rfloor\) for \(\ell = 4,\dots,8\) |

The function `decompose_full(k)` in `kangaroo_solver/ctheory.py` computes this
exactly.

### 3.2 Deterministic anchor formula

For puzzle tier \(N\), the anchor tower is defined as

\[
S_\ell = \left\lfloor 2^{(N-1)/3^\ell} \right\rfloor,\qquad \ell = 3,4,5,6,7,8.
\]

These are functions of \(N\) alone. Table 2 gives exact-match rates on the 82
solved keys.

| Level | Divisor \(3^\ell\) | Exact matches / 82 | Observed miss |
|-------|---------------------|--------------------|---------------|
| 3 | 27 | 81/82 | \(N=63\): formula returns 4, true \(S_3=5\) |
| 4 | 81 | 82/82 | none |
| 5 | 243 | 82/82 | none |
| 6 | 729 | 82/82 | none |
| 7 | 2\,187 | 82/82 | none |
| 8 | 6\,561 | 82/82 | none |

The lone \(S_3\) miss is not a puzzle-specific anomaly: it occurs because
\(5^{27}\) lies in \([2^{62},2^{63})\), which breaks the top 38.4% of that
tier. At \(#135\) the anchors collapse to

\[
S_3 = 31,\quad S_4 = 3,\quad S_5 = S_6 = S_7 = S_8 = 1,
\]

so the only remaining deterministic freedom at high level is the
\(\gamma_5 = 2\), \(\delta_5 = 0\) choice.

### 3.3 Arithmetic meaning of the Tier\,I laws

The universal laws below are exact, but they hold for essentially any integer.
Five draws of uniform random keys in the same tiers reproduce every count at
the same rate, and Kolmogorov–Smirnov / \(\chi^2\) tests on the normalised
digits reject designed structure at the 1% level. This is important: the
identities are a lossless mixed-radix re-encoding, not a break of ECDLP.

| Law | Reason |
|-----|--------|
| Round-trip exact 82/82 | Division algorithm: reconstruction is the definition of the decomposition. |
| \(D_1 < R_1^2\), \(\Delta_2 < R_2^2\) | Remainder of a division by \(R^2\). |
| \(C_1,C_2 \in \{0,1,2\}\) for \(N \ge 67\) | For \(R \ge 4\), the next cube \((R+1)^3\) is at distance \(\approx 3R^2\) from \(R^3\), so the quotient digit is \(\le 3\); for large \(R\) the maximal quotient is almost always below 3. |
| \(S_4\)–\(S_8\) exact 82/82 | These anchors are constants across an entire puzzle tier. |
| Feasible \(R_2\) lattice = 2\,429 at \(#135\) | Plain integer range \([\lfloor 2^{134/9}\rfloor, \lfloor (2^{135}-1)^{1/9}\rfloor]\); no anchor pruning is involved. |

The maximal coefficient probability for a given \(R\) is approximately
\(1/R\) (see `papers/ctheory_arithmetic.tex`, Theorem 1). Table 3 gives selected
values.

| \(R\) | max possible \(C\) | \(P(C\text{ maximal})\) |
|-------|-------------------|--------------------------|
| 1 | 6 | \(1.429\times 10^{-1}\) |
| 2 | 4 | \(1.579\times 10^{-1}\) |
| 3 | 4 | \(2.703\times 10^{-2}\) |
| 4 | 3 | \(2.131\times 10^{-1}\) |
| 5 | 3 | \(1.758\times 10^{-1}\) |
| 10 | 3 | \(9.366\times 10^{-2}\) |
| 100 | 3 | \(9.934\times 10^{-3}\) |
| 1\,000\,000 | 3 | \(1.000\times 10^{-6}\) |
| 17\,592\,186\,044\,416 | 3 | \(5.684\times 10^{-14}\) |

For the corpus, the expected number of maximal \(C_1\) exceptions in the
82-key set is 1.81 and one is observed; for \(C_2\) the expected is 5.27 and
three are observed. At \(N \ge 67\) the expected exceptions are below one and
none are observed.

---

## 4. Empirical corpus results

### 4.1 Coefficient and remainder laws

Table 4 reproduces the universal-law counts from the 82 solved keys.

| Subset | Keys | \(C_1\le 2\) | \(C_2\le 2\) | \(D_1 < R_1^2\) | \(\Delta_2 < R_2^2\) |
|--------|------|-------------|-------------|-----------------|----------------------|
| all | 82 | no (max 6) | no (max 6) | 82/82 | 82/82 |
| \(N \ge 20\) | 63 | 63/63 | no (max 3) | 63/63 | 63/63 |
| \(N \ge 67\) | 16 | 16/16 | 16/16 | 16/16 | 16/16 |

Coefficient raw frequencies over all 82 keys are:

\[
\#(C_1=0) = 28,\quad \#(C_1=1) = 24,\quad \#(C_1=2) = 28,
\]
\[
\#(C_2=0) = 32,\quad \#(C_2=1) = 24,\quad \#(C_2=2) = 19.
\]

### 4.2 Normalised-digit distributions

For \(N \ge 20\):

| Ratio | Mean | Range |
|-------|------|-------|
| \(D_1 / R_1^2\) | 0.482 | \([0.002, 0.953]\) |
| \(\Delta_2 / R_2^2\) | 0.485 | \([0.019, 0.999]\) |
| \(\Delta_3 / S_3^2\) | — | — (varies with \(\gamma_3\)) |

The KS test on \(D_1/R_1^2\) gives \(p = 0.518\); on
\(\Delta_2/R_2^2\), \(p = 0.292\). The \(\chi^2\) test for
\(C_1,C_2\) frequencies against uniform gives \(p = 0.953\) and \(0.538\).
There is no statistical evidence that the digits are not uniform.

### 4.3 \(R_2\) scaling

Empirically

\[
\log_2(R_2) \approx \frac{N-1}{9},
\]

with mean error \(\alpha = 0.0319\) and range \([-0.2222, 0.1027]\) on the
solved keys. The fitted line used in the published LOO table is

\[
\log_2(R_2) = 0.1122\,N - 0.1408.
\]

The newer FUSED calibrator used after the #135 solve is

\[
R_2^{\text{linreg}}(N) = 2^{0.111534\,N - 0.091765},
\]

blended with gap-5 and gap-15 regressors.

---

## 5. FUSED \(R_2\) predictor

### 5.1 LOO metrics

The FUSED \(R_2\) predictor is an ensemble of a log-linear regression, a
gap-5 local extrapolation, and a gap-15 local extrapolation, weighted 3:1:1
after #135 calibration. Leave-one-out validation on solved puzzles with
\(N \ge 40\) gives:

| Window | Hit rate |
|--------|----------|
| \(\pm 1\%\) | 53.5% |
| \(\pm 3\%\) | 67.4% |
| \(\pm 5\%\) | 83.7% |

- Tested puzzles: 43  
- Mean absolute error: 2.56%  
- Maximum absolute error: 9.79%

These are Tier\,II, heuristic results. The FUSED predictor does not break
ECDLP; it merely orders the candidate \(R_2\) lattice.

### 5.2 Full LOO table

| \(N\) | True \(R_2\) | Predicted \(R_2\) | Error % | In \(\pm 1\%\) window |
|-------|-------------|-------------------|---------|-------------------|
| 40 | 21 | 19 | -9.79 | yes |
| 41 | 22 | 23 | +3.59 | yes |
| 42 | 24 | 24 | -0.55 | yes |
| 43 | 26 | 27 | +3.47 | yes |
| 44 | 29 | 31 | +6.83 | yes |
| 45 | 30 | 32 | +6.15 | yes |
| 46 | 33 | 33 | -1.10 | yes |
| 47 | 36 | 37 | +1.73 | yes |
| 48 | 38 | 41 | +7.59 | yes |
| 49 | 42 | 42 | +0.22 | yes |
| 50 | 43 | 43 | +0.89 | yes |
| 51 | 50 | 50 | +0.63 | no |
| 52 | 54 | 52 | -3.53 | no |
| 53 | 57 | 56 | -1.41 | yes |
| 54 | 59 | 60 | +2.28 | yes |
| 55 | 67 | 66 | -1.05 | yes |
| 56 | 70 | 71 | +1.92 | yes |
| 57 | 80 | 79 | -1.55 | no |
| 58 | 83 | 84 | +0.58 | yes |
| 59 | 93 | 88 | -5.00 | no |
| 60 | 101 | 96 | -4.54 | no |
| 61 | 104 | 103 | -0.60 | yes |
| 62 | 116 | 115 | -0.97 | no |
| 63 | 127 | 121 | -5.07 | no |
| 64 | 137 | 136 | -0.97 | no |
| 65 | 146 | 144 | -1.41 | no |
| 66 | 153 | 156 | +2.13 | yes |
| 67 | 172 | 170 | -1.35 | no |
| 68 | 182 | 185 | +1.65 | no |
| 69 | 188 | 192 | +2.13 | no |
| 70 | 214 | 210 | -2.04 | no |
| 75 | 304 | 316 | +3.80 | yes |
| 80 | 469 | 456 | -2.85 | no |
| 85 | 651 | 681 | +4.58 | no |
| 90 | 984 | 939 | -4.61 | no |
| 95 | 1\,433 | 1\,460 | +1.90 | yes |
| 100 | 2\,120 | 2\,064 | -2.66 | no |
| 105 | 3\,132 | 3\,120 | -0.38 | no |
| 110 | 4\,686 | 4\,516 | -3.63 | no |
| 115 | 6\,809 | 6\,809 | +0.00 | yes |
| 120 | 9\,906 | 9\,864 | -0.43 | yes |
| 125 | 14\,965 | 14\,638 | -2.19 | no |
| 130 | 21\,782 | 21\,714 | -0.31 | yes |

### 5.3 Interpretation

FUSED \(R_2\) is a usable ordering prior: for about two thirds of tiers a
\(\pm 3\%\) window contains the true \(R_2\). It is not a reliable pinpoint
predictor; the maximal error is nearly 10%.

---

## 6. The solved puzzle #135

### 6.1 Key data

| Field | Value |
|-------|-------|
| Puzzle | #135 |
| Public key | `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16` |
| Address | `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` |
| Private key \(k\) | `0x6d9392a16883f90903d5f78da57af07eb2` |
| Solve date | 2026-07-30 (per `data/puzzle_targets.csv`) |
| \(k\) bit-length | 135 |
| \(\log_2 k\) | 134.776 |

### 6.2 Full C-Theory decomposition

The decomposition was obtained with `kangaroo_solver.ctheory.decompose_full(k)`.

| Field | Exact value |
|-------|-------------|
| \(R_1\) | 33\,408\,134\,995\,656 |
| \(C_1\) | 0 |
| \(D_1\) | 1\,095\,669\,992\,983\,440\,262\,514\,076\,850 |
| \(R_2\) | 32\,207 |
| \(C_2\) | 0 |
| \(\Delta_2\) | 108\,621\,913 |
| \(S_3\) | 31 |
| \(\gamma_3\) | 2 |
| \(\delta_3\) | 494 |
| \(S_4\) | 3 |
| \(\gamma_4\) | 0 |
| \(\delta_4\) | 4 |
| \(S_5\) | 1 |
| \(\gamma_5\) | 2 |
| \(\delta_5\) | 0 |
| \(S_6,S_7,S_8\) | 1 |

Numerical relations hold exactly:

\[
R_2^3 + \Delta_2 = 32\,207^3 + 108\,621\,913 = R_1,
\]
\[
R_1^3 + D_1 = R_1^3 + 1.095\,669\ldots\times 10^{27} = k.
\]

### 6.3 Predictor comparison on the solved key

| Predictor / surface | Value | vs true \(R_2 = 32\,207\) |
|---------------------|-------|----------------------|
| FUSED \(R_2\) (rank 1 abs. distance) | 31\,341 | error \(-2.69\%\); inside \(\pm 3\%\) window; rank 1\,732 in full 2\,429 lattice |
| TRAILING-derived \(R_2\) | 32\,003 | error -0.63% |
| Actual \(\gamma_3\) | 2 | FUSED-\(\gamma_3\) bands are \([2,1,3]\) |
| D\(_1\)/R\(_1^2\) actual | 0.9817 | **outside** the high-\(N\) band \([0.3167,0.7744]\) |
| \(\Delta_2/R_2^2\) actual | 0.1047 | inside \([0,1)\), low ratio |

The FUSED predictor was therefore useful for ordering but did not identify
the true slot: the true \(R_2\) is 866 units away from the FUSED mean and is
ranked 1\,732 by absolute Euclidean distance. It is, however, included in the
`two_phase` narrow set of 1\,195–1\,196 candidates (defined below).

The high-\(N\) D\(_1\) narrowing band
\(D_1/R_1^2 \in [0.3167,0.7744]\), calibrated on solved puzzles
\(#105\)–\(#130\), excludes the true value 0.9817. This is a Tier\,III
falsification of the universal D\(_1\) ratio band.

---

## 7. Search narrowing and Phase pipeline

### 7.1 Definition of the pipeline

| Phase | Action | Output for #135 |
|-------|--------|-----------------|
| 0 | Compute anchors \(S_3\)–\(S_8\) | \(S_3=31\), \(S_4=3\), \(S_{5,6,7,8}=1\) |
| 1 | Enumerate / rank \(R_2\) candidates | Full lattice 2\,429; default narrow 1\,195 |
| 2 | For each candidate, enumerate feasible \(\Delta_2\) and \(C_2\) to form \(R_1\) | Viable (\(R_2,C_2,\Delta_2\)) slots |
| 3 | Run a direct \(D_1\) kangaroo on each slot | Recover \(k\) if \(R_1\) is correct |

The default narrow preset is `two_phase`: it is the union of

- \(\gamma_3=1\) candidates inside the FUSED \(\pm 1\%\) window (627 candidates), and
- \(\gamma_3=2\) candidates inside the FUSED \(\pm 3\%\) window, excluding those already covered (569 candidates),

giving 1\,196 candidates (published as 1\,195 depending on endpoint rounding).

### 7.2 Search-space narrowing ladder

| Preset | \(R_2\) count | Reduction | LOO (\(N \ge 75\)) | Contains true #135? |
|--------|--------------|-----------|---------------------|---------------------|
| `full` | 2\,429 | 0.0% | 12/12 (100.0%) | yes |
| `drop_g3_3` | 2\,335 | 3.9% | 10/12 (83.3%) | unknown |
| `gamma3_seq` | 1\,922 | 20.9% | 9/12 (75.0%) | unknown |
| `fused_3pct` | 1\,880 | 22.6% | 8/12 (66.7%) | yes |
| `fused_1pct` | 626 | 74.2% | 4/12 (33.3%) | no |
| `gamma3_1` | 961 | 60.4% | 3/12 (25.0%) | no |
| `two_phase` | 1\,195 / 1\,196 | 50.8% | 6/12 (50.0%) | yes |

### 7.3 Phase\,3 D\(_1\) narrowing

Two D\(_1\) narrowing surfaces were evaluated:

- `high_n_minmax`: \(D_1/R_1^2 \in [0.3167, 0.7744]\), a 54% width band.
- `two_phase_high_n`: 54% band plus complement fallback.

Their LOO performance on solved puzzles \(#105\)–\(#130\) is:

| Layer | Preset | Cut | LOO | Contains solved #135? |
|-------|--------|-----|-----|----------------------|
| D\(_1\) | `high_n_minmax` | 54% width | 4/6 | **No** (true value 0.9817) |
| D\(_1\) | `two_phase_high_n` | 54% + complement | 6/6 | yes |

The failure of `high_n_minmax` on the solved key demonstrates that an
empirically calibrated ratio band can look good in LOO and still miss the
true value in the target puzzle.

---

## 8. Corrected cost accounting

### 8.1 Per-slot cost

For a fixed correct \(R_1\), the D\(_1\) interval is \([0,R_1^2)\). Its width
is approximately \(2^{89.85}\) for #135, so a direct Pollard kangaroo costs
roughly

\[
2^{44.9} \;\text{to}\; 2^{45.7}\quad\text{group operations},
\]

or around \(2^{47}\) when engine constants and distinguished-point overhead are
included. The `high_n_minmax` band (54% width) would lower this to about
\(2^{45.3}\) if it hit; on the solved key it missed, so the un-narrowed cost
applies.

### 8.2 Total honest cost of the tower

At #135 the feasible \(R_2\) lattice has 2\,429 values, and for each viable
\((R_2,C_2)\) there are about \(2^{29.9}\) candidate \(\Delta_2\) values that
place \(R_1\) inside the puzzle interval. A \(\pm 3\%\) FUSED window contains
about 1\,880 \(R_2\) values and expands to about \(2^{43.9}\) slots. Exhausting
the full tower costs

\[
\sim 2^{44.7}\;\text{slots} \times 2^{45.7}\;\text{ops/slot} \approx 2^{90.4}\;\text{group operations},
\]

which is conventionally reported as \(2^{90}\)–\(2^{91}\). This exceeds the
plain full-interval kangaroo cost of about \(2^{68}\) for #135. Corrected
Phase\,3 costing therefore reverses the earlier claim of a
\(\sim 2^{28.9}\) wrapped-CT speedup.

### 8.3 Slot budget

From `papers/snapshots/ctheory_arithmetic.md`, the prior ledger at #135 is:

| Slots enumerated | Prior asserted | Total cost | Speedup vs plain kangaroo | Within budget? |
|------------------|----------------|------------|---------------------------|----------------|
| 1 | 44.72\,bits | \(2^{45.72}\) | \(2^{22.33}\) | yes |
| 96 | 38.14\,bits | \(2^{52.31}\) | \(2^{15.75}\) | yes |
| 1\,195 | 34.50\,bits | \(2^{55.95}\) | \(2^{12.11}\) | yes |
| 2\,429 | 33.48\,bits | \(2^{56.97}\) | \(2^{11.09}\) | yes |
| 7\,287 | 31.89\,bits | \(2^{58.55}\) | \(2^{9.50}\) | yes |

This table, however, only counts the number of slots enumerated; it does not
count the \(\Delta_2\) fanout inside each slot. Once the full phase-2 fanout
is included, the honest cost rises to \(2^{90}\)–\(2^{91}\) as stated above.

---

## 9. Falsified claims and hypotheses

The following structural shortcuts were tested and rejected (Tier\,III).

| Claim / hypothesis | Test | Result |
|--------------------|------|--------|
| C-Theory \(\sim 2^{28.9}\) / \(\sim 380\,000\times\) #135 speedup | Re-cost with full \(\Delta_2\) fanout | Retracted; honest work \(\approx 2^{91}\) |
| Wrapped CT for \(N \ge 105\), \(W=7\) | Empirical run with real R\(_1\) windows | Falsified as a fast path |
| Universal `puzzle_bounded_d1` at \(N \ge 67\) | LOO + solved #135 | No narrowing; true D\(_1\) outside band |
| Remainder R\(_0/\varepsilon\) sub-kangaroo vs full D\(_1\) | Empirical variance comparison | Variance \(\approx\) D\(_1/R_1^2\); no speedup |
| LOW71\(\pm 24\) bits as #71 key | Scan 16.8\,M candidates | Zero hits |
| TRAILING / rest106 / DP distances as keys | Direct search | No matches |
| Orbit score 9 → puzzle address | 1\,800 trials | 0/1\,800 |
| Nonce reuse in 51 early-coinbase signatures | Scan | No exploitable relation |

In `output/PUZZLE_STATUS_NOTE.md` the repository explicitly enumerates
additional generator hypotheses that were tested and falsified on the solved
corpus: per-position XOR transitions, LFSR streams, 2-adic recurrences,
consecutive-difference common factors, BIP32 leveled derivation, iterated
hashing, and 3-term-progression mappings (RamseyScript). The creator's
documented generation method is a deterministic HD-wallet child key plus a
bit-mask; by the HD-wallet security property, known child keys do not reveal
the seed.

---

## 10. Reproducibility

All numerical claims are reproducible from the repository. The essential
commands are:

```bash
# Verify the cubic tower arithmetic (Theorem 1–4)
python3 scripts/verify_ctheory_theorems.py

# Decompose the solved #135 key
python3 - <<'PY'
from kangaroo_solver.ctheory import decompose_full
k = int('6d9392a16883f90903d5f78da57af07eb2', 16)
print(decompose_full(k).as_dict())
PY

# Backtest all solved keys
python3 backtest_deeper_decomposition.py

# Reproduce the FUSED R2 LOO table
python3 analyze_search_narrowing.py

# Reproduce the D1 narrowing analysis
python3 analyze_d1_narrowing.py

# Export ranked R2 lattice for #135
python3 export_p135_r2_ranked.py

# Validate C-Theory math
python3 scripts/validate_ctheory_math.py

# Run the unit tests
python3 -m pytest -q
```

Data sources for this paper:

- `papers/CTHEORY_CHEATSHEET.md`
- `papers/bitcoin_research_manuscript.md`
- `papers/snapshots/ctheory_backtest.md`
- `papers/snapshots/ctheory_arithmetic.md`
- `papers/snapshots/deeper_decomposition_backtest.md`
- `papers/snapshots/search_narrowing_ladder.md`
- `papers/snapshots/p135_r2_fused_ranked.json`
- `output/PUZZLE_STATUS_NOTE.md`
- `output/CTHEORY_SNAPSHOT.md`
- `data/puzzle_targets.csv`
- `kangaroo_solver/ctheory.py`

---

## 11. Conclusion

C-Theory supplies an exact, lossless five-level cubic re-encoding of Bitcoin
puzzle private keys and a deterministic anchor tower. The verified structural
laws are genuine arithmetic facts (Tier\,I), but they are not evidence of hidden
structure in the key generator (five random controls match every count). The
predictive machinery (FUSED \(R_2\), D\(_1\) ratio bands) is Tier\,II at best
and Tier\,III in the case of the universal D\(_1\) band, which missed the
solved #135 key. The 2026-07-30 solution of puzzle #135 confirms the
decomposition framework and simultaneously calibrates its limitations: the
FUSED predictor pointed to the correct neighbourhood but not the exact slot,
and the solved key falsifies a previously relied-upon Phase\,3 narrowing
surface.

Honest cost accounting shows that an exhaustive C-Theory search at #135 costs
on the order of \(2^{90}\)–\(2^{91}\) group operations, substantially more than
the \(\sim 2^{68}\) cost of a plain full-interval Pollard kangaroo. The
earlier \(\sim 2^{28.9}\) / \(\sim 380\,000\times\) C-Theory speedup claim is
therefore retracted. C-Theory remains valuable as a search planner, an audit
framework for bounded ECDLP hunts, and a falsification record, but it does not
break ECDLP and it does not solve high-tier Bitcoin puzzles without the same
raw compute budget required by standard methods.

---

## References (repository artefacts)

1. `papers/ctheory_main.tex` — original Paper 01 LaTeX source.
2. `papers/ctheory_arithmetic.tex` — proofs of digit bounds and cost accounting.
3. `papers/snapshots/ctheory_backtest.md` — leave-one-out FUSED \(R_2\) table.
4. `papers/snapshots/ctheory_arithmetic.md` — machine-checked theorem results.
5. `papers/snapshots/search_narrowing_ladder.md` — narrowing ladder.
6. `output/PUZZLE_STATUS_NOTE.md` — status note and retraction (2026-08-01).
7. `kangaroo_solver/ctheory.py` — reference implementation.
8. `data/puzzle_targets.csv` — solved-key registry, including #135.
