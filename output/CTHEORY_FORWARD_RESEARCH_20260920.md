# Forward prediction research — 2026-09-20

No private key was recovered and no GPU search was launched. Two new bounded
experiments investigated the remaining R2 signal and the precision of the
remainder predictors. They do not establish a minutes-on-GPU solution.

## Experiment 1: R2 predictions against uniform synthetic corpora

Source: `checks/ctheory_forward_null_20260920.py` and its adjacent contract.
Raw output and validated provenance: `checks/artifacts/ctheory_forward_null_20260920/`.
Base revision: `50b2df77f813b1a4cbd6dcaa4186ca1fa7451d15`, with pre-existing dirty files.

The primary predictor is a forward-only variant of FUSED: global regression is
refitted using indices >=67 strictly below the target; the local Gaussian
regression and gap predictors likewise use only earlier indices. The production
hardcoded global fit is not used. A dependency check changes the target and all
future roots and confirms unchanged predictions. This removes direct target
leakage, not historical model-selection bias. It is an index-ordered test, not a
reconstruction of the dates keys became public.

Evaluate at N=95,100,...,135. For each R2 interval [a,b], count scalar coverage
exactly by intersecting [a^9,(b+1)^9) with [2^(N-1),2^N). The statistic is
sum(hit - covered_fraction). Repeat the same prediction/fitting procedure on
2000 independent uniform synthetic corpora, with the same index availability
and Python MT19937 seed 20260920. The empirical upper-tail counts measure how
often random corpora achieve at least the observed statistic.

| Rule | Observed hits / 9 | Sum of uniform coverage fractions | Null tail count / 2000 |
|---|---:|---:|---:|
| Forward FUSED +/-2% (primary) | 7 | 4.7355 | 121 |
| Forward FUSED nearest 96 R2 (diagnostic) | 5 | 2.4926 | 23 |
| Gap-five +/-2% (diagnostic) | 5 | 3.9247 | 333 |

The primary misses #110 and #125. Top-96 misses #110, #120, #125 and #135;
on N>=105 it hits only 3/7. The 96-root width covers 81.65% of #95's interval
but only 4.42% of #135's, so the aggregate 5/9 must not be quoted as a calibrated
probability for #140. The narrower rule is an interesting retrospective signal,
not a guarantee or independent prospective validation. The three methods and
historical selection of this research family also preclude interpreting the
diagnostic tail fraction as decisive discovery evidence.

For #140, this forward variant predicts R2 approximately 47286.44:

| Rule | Scalar fraction covered | Covered interval width, log2 |
|---|---:|---:|
| +/-2% R2 | 0.58577 | 138.228 |
| Nearest 96 R2, 47239 through 47334 | 0.030994 | 133.988 |

These are optional search priorities, not exclusions of the complement. Even
if R2=47286 were known exactly, its scalar fiber has width
224977906136567524387886323720815617911, approximately 2^127.403.
Thus R2 prediction alone does not establish the desired computational scale.
No hardware throughput assumption is used in this conclusion.

## Experiment 2: exact remainder precision with true roots supplied

Source: `checks/ctheory_remainder_precision_20260920.py` and adjacent contract.
Raw output and validated provenance: `checks/artifacts/ctheory_remainder_precision_20260920/`.

For N=105,110,...,135 grant the true R1 and R2, then predict each remainder by
scaling every earlier key's corresponding normalized remainder (indices >=67).
For target scale L and previous remainder d with scale L_previous, the candidate
is floor(d*L/L_previous), computed entirely with integer arithmetic. This removes
floating-point precision as a possible explanation for failures. The test even
allows the best of all earlier ratios to be selected using the true answer;
that best-case diagnostic is not itself an executable predictor for #140.

| Check | Hits / 7 |
|---|---:|
| Any earlier ratio predicts exact Delta2 | 0 |
| Any earlier ratio predicts Delta2 within +/-10000 | 0 |
| Any earlier ratio centers a width-2^40 D1 band containing the answer | 0 |
| Gap-five ratio centers such a D1 band | 0 |
| Fixed 0.97 ratio centers such a D1 band | 0 |

For #135, even the best earlier D1 ratio misses by
231313842836307096634672033; the centered band half-width is only 549755813888.
The best earlier Delta2 ratio misses by 11694018. These failures persist despite
granting the correct higher digits that would themselves be unknown for #140.
This tests these ratio families, not every conceivable predictor or algebraic
attack. No private keys were enumerated.

## Interpretation and checkpoint

The useful surviving result is a modest, unvalidated R2 ordering signal. It
does not carry over to precise remainder selection. The new evidence rules out
claiming that scaling these past ratios reliably supplies a small D1 band,
even conditional on perfect R2/R1 selection.

Both bounded runs completed, passed their provenance validators, and retained
input hashes, bounds, exact commands and software versions. Root inequalities,
interval membership and prediction dependencies were checked. The mathematical
interpretation and new code received local self-review, not independent review.
Existing solvers, deployments and old results were not edited.

The next substantive input must supply target-specific information about R1 or
the remainders, or a justified generator relation. Another curve fit to the same
small corpus or another batch of these guessed bands would not resolve the
identified gap. There is no evidence-backed fast recovery route ready for a
GPU launch from these experiments. The original puzzle-solving objective remains
unresolved; these findings are not a proof that future mathematical progress is
impossible.
