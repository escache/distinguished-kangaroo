# C-theory mathematical investigation — 2026-09-20

Neither puzzle #71 nor #140 was solved. The proposed implication from the
C-theory representation to a practical mathematical recovery is **incomplete,
with the smallest missing implication being extraction of unknown scalar
digits from the target without enumerating their possibilities**. This is a
self-review, not independent referee certification or an impossibility theorem.

## Target and provenance

The requested result is a scalar in either puzzle's advertised interval whose
compressed public-key HASH160 matches #71, or whose scalar multiple of G matches
#140's public key. No kangaroo, large brute-force search, cloud deployment, or
transaction was run. #140 is the more directly accessible algebraic target
because the local data contains its public key; that does not establish that
it is easier overall. #71 has 2^70 candidates but no recorded public key.

Base Git revision: `50b2df77f813b1a4cbd6dcaa4186ca1fa7451d15`. The tree already
contained modified deployment files and many untracked research files. Existing
files were preserved. Relevant OMP sessions (UTC filename timestamps) were:

- `2026-09-19T22-22-53-253Z_01a0bbc3-e745-7766-b5be-569bd829b9c9.jsonl`
- `2026-09-19T23-40-05-106Z_01a0bc0a-9472-7260-95f6-c322ed50cf7c.jsonl`
- `2026-09-20T00-22-40-873Z_01a0bc31-93e9-7159-8437-129bdbeb482c.jsonl`

The last session deployed CPU shards on GPU-equipped pods. It did not establish
a working GPU implementation of the new band search. The saved local
`cpu_band_d1_p140_batch2_runpod/ROLLUP.json` reports 56 shards, 2688 slots,
zero hits and zero solved shards. This is saved evidence, not a live pod check.

## Route 1: invert the cubic representation

For each integer k >= 1 set R=floor(cuberoot(k)), and perform Euclidean division

    k-R^3 = C R^2 + D,    0 <= D < R^2.

This uniquely defines C and D and reconstructs k exactly. Also

    0 <= k-R^3 <= 3R^2+3R,

so C can equal 3 even for large R. The coefficients {0,1,2} are not exhaustive.
Iterating gives R2=floor(k^(1/9)). Consequently an R2 value r corresponds
exactly to k in [r^9,(r+1)^9-1], intersected with the puzzle interval.
The decomposition therefore partitions the original possibilities; it does
not by itself remove any. Reconstruction and the nested-root identity passed
on all 83 recorded solved keys in the independent arithmetic check.

Given Q=kG, the equation

    Q = (R^3+C R^2)G + DG

allows computing the residual point only after R and C are supplied. It does
not supply an operation to read the scalar R from Q. A coordinate cube root
in the curve's base field is not an integer cube root of its discrete logarithm.
For a fixed nonnegative C, put g(R)=R^3+C R^2. Then

    g(R+1)-g(R) = 3R^2+(3+2C)R+1+C > R^2.

Thus the fixed-C windows g(R)+[0,R^2) for successive R are disjoint.
A wrong Delta2 changes R1, so searching D1 within that guessed slot is not
a correction mechanism for the wrong higher digit.

Result: representation proved; recovery implication missing. This argument
does not exclude an additional, presently unknown predictor or curve attack.

## Route 2: infer digits from the known-key sequence

The latest OMP audit's uniform baseline for R2 clustering is incorrect.
Let U be continuous uniform on [1/2,1), and X=U^(1/9). Direct integration gives

    E[X^j] = 18/(9+j) * (1-2^(-(9+j)/9)),  j=1,2.

Hence E[X]=0.96671275894 and sd(X)=0.02118106577, not 0.095.
The exact discrete #140 calculation weights each r by

    min(2^140,(r+1)^9) - max(2^139,r^9)

for r=44590,...,48160, and gives sd(R2/2^(140/9))=0.02118106704.
The 17 solved keys with N>=67 have mean 0.96546653449 and population
standard deviation 0.01827219999. A slightly smaller observed spread does not
establish a predictor, particularly after fitting and selecting models on
those same observations. No significance or uniform-generation claim is made.

Re-running `PYTHONPATH=. python3 research/ctheory/blind_loo_backtest.py
--no-write` reproduced 0/7 exact Delta2 hits after target exclusion, versus
7/7 when the target's own ratio is included. The label "blind" has an additional
limitation: `kangaroo_solver/ctheory.py::r2_linreg` still uses fixed coefficients
described as fitted through #135. The September 8 audit already documents
this residual leakage. These checks do not establish a fully held-out R2 effect.

There is also a precise underdetermination result for sequence-only reasoning.
Let S be the finite set of solved puzzle indices, t an unsolved index, and
f a rational polynomial interpolating the solved pairs (i,k_i). For any
proposed value a at t, the rational polynomial

    f_a(x) = f(x) + (a-f(t)) * product_{i in S}(x-i)/(t-i)

matches every solved pair and satisfies f_a(t)=a. Thus fitting a sequence
without a justified generator class cannot uniquely determine the next key.
This statement concerns sequence observations only; the target address or
public key imposes an additional cryptographic verification constraint.

Result: the stated strong clustering evidence fails; no validated exact-digit
rule remains in the inspected code. Reopening requires an independently
specified generator relation or predictor evaluated without target leakage.

## Route 3: exploit point transformations or selected bands

For a known nonzero a modulo the prime subgroup order n,
Q -> aQ+bG corresponds to k -> ak+b mod n. It is invertible, with inverse
k=a^(-1)(k'-b) mod n. It preserves candidate cardinality when the candidate
set is transformed correctly. Such transformations can improve implementation
costs or exploit an actual prior, but are not alone a scalar-information source.
Likewise an endomorphism satisfying phi(G)=lambda G gives
phi(Q)=lambda kG, a computable transform of the same unknown scalar.
No new independent scalar equation follows just by applying it to Q.

The new `cpu_band_d1_hunt.py` performs BSGS inside guessed scalar intervals.
Its #135 self-test explicitly sets the band's center to the known true D1;
it tests conditional search correctness, not blind prediction. It also has
an assertion ending in `or True`, which cannot detect a failing condition.

Each of the reported 2688 #140 bands has width 2^40. Their union therefore
contains at most 2688*2^40 integers, regardless of overlap or clipping. Since
the puzzle interval contains 2^139 integers, its uniform-baseline coverage is

    at most 2688*2^40/2^139
    = 21/4951760157141521099596496896
    = approximately 4.24091622647e-27.

This is a counting bound, not the probability of a fixed unknown key. A higher
success estimate needs a separately justified nonuniform prior. The OMP value
around 8.6e-26 mixes small-sample empirical weights and uniform remainder
assumptions; it is not an exact uniform coverage calculation or calibrated odds.

The true integer S3=floor(k^(1/27)) can be either 35 or 36 for #140, so claiming
S3=35 for the entire interval is false (k=36^27 is a counterexample within it).
This alone does not prove the current lattice drops those keys: its expanded
gamma range can represent R2 values beyond the canonical S3=35 cubic band.
Canonical roots and fixed-anchor representations must not be conflated.

Result: no information-producing transformation identified; tiny-band search
is not a pure-mathematical solution. Enlarging the same searches does not
address the user's constraint.

## Evidence and remaining obligation

The new standalone check is `checks/ctheory_math_20260920.py`; it uses exact
integer and rational arithmetic for counts, and floating point only for
reported moments. Its contract and bounded-run manifest are alongside it and
under `checks/artifacts/ctheory_math_20260920/`. The run completed within its
20-second wall limit and the provenance validator passed. It enumerates only
possible root values, not private keys. The report and formulas received a
local proof and prose self-review; no independent agent review was performed.

The original goal remains unresolved. The missing substantive input is an
exact relation that restricts the target scalar from public data without
assuming its digits, or an independently validated generator weakness.
The inspected sources provide neither. A possible new hypothesis should first
predict a held-out exact remainder or a provably containing interval and report
its scalar mass before any search is considered. Repeating existing band runs
or fitting another interpolation to the same keys is not such a hypothesis.
