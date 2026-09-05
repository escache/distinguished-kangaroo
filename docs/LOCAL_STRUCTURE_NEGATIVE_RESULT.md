# No Exploitable Local Structure in C-Theory Coordinates — A Negative Result

**Claim.** On the 83-key solved corpus, neither the raw key bits, nor the C-Theory
coefficient tower (C₁, C₂, γ₃…γ₈), nor the normalised remainder coordinates
(D₁, δ₂, δ₃) exhibit local structure that survives leave-one-out validation. Every
apparently restrictive cut is explained by one of three artefacts — overfitting,
finite-sample saturation, or integer-division quantisation — and none of them reduces
the ECDLP search cost for an unsolved target.

This is stated as a bounded, falsifiable negative: it constrains a specific family of
window-based cuts on specific coordinate streams at the resolution the corpus supports.
It is **not** a claim that the puzzle keys are provably uniform, nor a lower bound on
ECDLP, nor a statement about coordinate streams not tested here.

## Why this is worth writing down

The C-Theory programme's implicit hypothesis is that puzzle keys, viewed in the right
coordinates, are locally constrained — that some windows of some derived stream never
occur, so an enumeration can skip them. That hypothesis is cheap to *appear* to confirm
and expensive to actually test, because three distinct artefacts each produce a narrow,
convincing-looking window set on a small corpus. This document records the test, the
three controls, and the outcome, so the hypothesis does not have to be re-litigated.

## Method

The bound machinery is D. A. Klarner and R. L. Rivest, *A Procedure for Improving the
Upper Bound for the Number of n-Ominoes*, STAN-CS-72-263 (1972), §3:

1. Represent objects as sequences of weighted blocks, giving a rational generating
   function `F(x, y) = Q(x, y)/P(x, y)`.
2. Substitute `x = s`, `y = z/s` and clear denominators: `G(s, z) = s^v · P(s, z/s)`.
3. Compute `R(z) = Res_s(G, ∂G/∂s)` as an exact Sylvester determinant over ℤ[z].
4. The growth rate of the diagonal is bounded by `1/z*`, where `z*` is the smallest
   positive real root of `R`.
5. Refining the minimal cut (widening the window) gives a monotonically decreasing
   sequence of bounds — the paper's Table 1 procedure.

Here a "cut" is the set of length-`w` windows observed in a corpus of digit streams;
its growth rate `θ_w` is the per-symbol branching factor of the shift it defines. A
stream is *constrained* precisely when `θ_w` drops below the alphabet size.

Implementation: `kangaroo_solver/klarner_rivest.py`. Self-check — the implementation
reproduces both closed forms in the paper, Eden's `6.75` and the L-twigs' `2 + 2√2`,
and the bound dominates directly enumerated `t(n) = [1, 2, 6, 19, 63, 216, 760, 2725]`.
The machinery is therefore not the source of the negative outcome.

## The three controls

A drop in `θ_w` is meaningless unless all three of the following are ruled out.

### 1. Overfitting — leave-one-out coverage

A cut learned from the whole corpus always admits the whole corpus. The question is
whether it admits a *held-out* key. `loo_window_coverage` re-learns the cut with one
key removed and tests that key, for every key.

### 2. Finite-sample saturation — coupon collector

With `S` window samples and capacity `c = alphabet^w`, uniform sampling alone yields
only

```
E[distinct] = c · (1 − exp(−S/c))
```

distinct windows. Once `E[distinct] < 0.95·c` the corpus *cannot* fill the space, so a
narrow cut there is a statement about the corpus size, not the source.
`saturation_check` reports this regime as `sampling_limited`; genuine evidence
(`structure_evidence`) requires **fewer** windows than uniformity predicts while not
sampling-limited. Below the sampling-limited width, a full window set is a positive
confirmation of local uniformity rather than a null finding.

### 3. Quantisation — resolution filter

Remainders live in intervals of wildly different sizes (D₁ mod R₁², δ₅ mod S₅²), so
only the digits of the *normalised* ratio are cross-key comparable:

```
ratio_digits(value, modulus, base, length)  # base-b expansion of value/modulus ∈ [0,1)
```

These digits are i.i.d. uniform exactly when the remainder is uniform on its interval.
But if `modulus < base^length`, the low digits are artefacts of integer division rather
than data. `remainder_digit_streams` keeps a key only when `modulus ≥ base^length`, and
`usable_digit_length` picks the longest stream that at least `min_keys` keys support.

This control is not hypothetical. A first pass at fixed 32-bit ratios reported
δ₃ at `θ₁₀ ≈ 1.108` with an apparent 75% LOO coverage — a seemingly strong result. S₃²
cannot carry 32 binary digits at any tier in the corpus; the entire effect was
quantisation, and it vanishes under the filter. δ₃ supports **3** binary digits.

## Results

Full generated tables: `output/klarner_rivest_backtest.md` (regenerate with
`python3 backtest_klarner_rivest.py`).

### Raw key bits — locally uniform, confirmed

`θ_w = 2.0000` with 100% LOO coverage for every `w ≤ 6`. Key bits become
sampling-limited only at `w = 11`, and every narrower width has window ratio 1.0. So
this is a confirmed local uniformity, not a small-sample artefact — but it is also the
least interesting stream, since a puzzle key's bits are uniform by construction.

### Coefficient tower — overfitted

| Window | Admissible tuples | bits | LOO coverage |
|--------|-------------------|------|--------------|
| w=1 | 4,410 | 12.11 | 92.8% |
| w=2 | 743 | 9.54 | 79.5% |
| w=3 | 219 | 7.77 | 33.7% |

Refinement tightens the cut and destroys generalisation in the same motion: coefficient
values seen in a single solved key vanish under leave-one-out. Widening each level to
`[0, max_observed + margin]` restores coverage at `margin = +3`, at 3,840,000 tuples
(21.87 bits).

Critically, that 21.87 bits is a bound on **coefficient prefixes**, not on keyspace.
The tower fixes only the cubic coefficients and leaves every δ remainder free, so it
bounds how many (C₁, C₂, γ₃…γ₈) tuples a Phase-2 export must cover — it does not
shrink the interval any subsequent kangaroo search must sweep.

### Remainder coordinates — the coordinates that mattered

These are the coordinates a structured key generator would actually bias, so they are
the real test of the hypothesis.

| Level | Keys × digits | Informative regime | Outcome |
|-------|---------------|--------------------|---------|
| D₁ | 40 × 29 | `w ≤ 8` | `θ_w = 2.0` to `w=6`, ratio 1.00; `θ₈ = 1.93` at 57.5% LOO |
| δ₂ | 42 × 9 | `w ≤ 5` | `θ_w = 2.0`, ratio 1.00; drops only once sampling-limited |
| δ₃ | 40 × 3 | `w ≤ 3` | `θ_w = 2.0`, ratio 1.01 |
| δ₄, δ₅ | — | none | no tier has the resolution for even one digit |

**No level exhibits `structure_evidence` at any width.** Every width where the bound
drops is a width where LOO coverage collapses while the window ratio stays ≈ 1.0 — the
overfitting signature: the windows are all present, the corpus simply cannot cover them.

## Cost consequence

The projected bits saved on #135 and #140 is `0.0`. The search cost is therefore the
unmodified kangaroo cost:

| Puzzle | Interval | Kangaroo ops | GPU-years @ 2 Gop/s |
|--------|----------|--------------|---------------------|
| #135 | 2¹³⁴ | ≈ 2⁶⁸·⁰⁶ ≈ 3.07 × 10²⁰ | ≈ 4,900 |
| #140 | 2¹³⁹ | ≈ 2⁷⁰·⁵⁶ ≈ 1.74 × 10²¹ | ≈ 27,500 |

No coordinate transformation tested here moves that exponent. The remaining levers are
throughput (fleet size against the existing Phase-2 export) and a generator weakness in
some coordinate not covered by this analysis.

## What would falsify this

The result is deliberately narrow, and any of the following would overturn it:

1. **A structural forbidden-window rule.** A cut derived from the generator hypothesis
   rather than from observation — one that forbids windows *a priori* — is not subject
   to the LOO objection at all, since it does not depend on the corpus.
2. **More keys.** The sampling-limited widths (D₁ beyond `w = 8`, δ₂ beyond `w = 5`) are
   untested, not cleared. The corpus, not the method, is the limit there.
3. **An untested coordinate.** Notably the TRAILING_138 prior and the γ₃ lattice-filtered
   R₂ tuples, and any coordinate whose modulus grows fast enough to carry real
   resolution at high tiers.
4. **A cost-weighted cut.** Weighting blocks by their true search cost (`x^cost`) turns
   the bound into a statement about kangaroo operations rather than tuple counts. That
   changes what is being bounded, and is the one variant that could matter to the GPU
   budget even without any local structure at all.

## Reproducing

```bash
pip install -e ".[dev]"                          # Cursor Cloud: already installed
python3 backtest_klarner_rivest.py               # full analysis + report
python3 backtest_klarner_rivest.py --reference-only   # paper self-check only
python3 -m pytest tests/test_klarner_rivest.py -q     # 34 tests
```

Useful flags: `--remainder-levels`, `--digit-base`, `--digit-length` (override the
adaptive length), `--min-keys` (keys required at the chosen resolution), `--min-n`.

Outputs land in `output/klarner_rivest_backtest.{json,md}`.

## References

- D. A. Klarner and R. L. Rivest. *A Procedure for Improving the Upper Bound for the
  Number of n-Ominoes.* Stanford CS Technical Report STAN-CS-72-263, 1972.
- `docs/JOC_METHODS_REPRODUCIBLE.md` — companion negative/positive method audit.
- `docs/WEAK_ENTROPY_METHODS.md` — generator-weakness hypotheses (the class of attack
  that this result does *not* rule out).
