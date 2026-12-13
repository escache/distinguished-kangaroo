# UniMath corpora verification — solved puzzle keys

Corpus: **83** known private keys. Library: [https://unimath.github.io/agda-unimath](https://unimath.github.io/agda-unimath). Regenerate: `python3 scripts/verify_unimath_corpora.py`.

## Corpus summary

- Keys: **83**
- C1 histogram: `{0: 29, 1: 24, 2: 28, 3: 1, 6: 1}`
- C2 histogram: `{0: 33, 1: 24, 2: 19, 3: 5, 5: 1, 6: 1}`

## Theorem battery

| UniMath module | Theorem | passed | total | ok | detail |
|---|---|---|---|---|---|
| `euclidean-division-natural-numbers` | `eq-euclidean-division-ℕ` | 415 | 415 | yes | quotient·anchor² + remainder = excess; remainder < anchor² |
| `cubes-natural-numbers` | `cube-ℕ / Horner round-trip` | 498 | 498 | yes | anchor³ + coeff·anchor² + rest reconstructs each parent value |
| `binomial-theorem-natural-numbers` | `binomial-theorem-ℕ (cubic digit span)` | 415 | 415 | yes | (anchor+1)³−anchor³ = 3a²+3a+1 bounds coeff and rest |
| `powers-of-two` | `tier interval 2^(n−1) ≤ k < 2^n` | 83 | 83 | yes | each puzzle key lies in its declared bit-width interval |
| `strict-inequality-natural-numbers` | `rest < anchor²` | 415 | 415 | yes | strict upper bound on Euclidean remainders in cubic digits |
| `floor-nonnegative-rational-numbers` | `nested floor radicals collapse` | 498 | 498 | yes | iterated floor-cube-root equals single floor k^(1/3^l) |
| `congruence-integers` | `excess ≡ coeff·anchor² + rest (mod anchor²)` | 83 | 83 | yes | cubic digit split is a congruence modulo anchor² |
| `linear-congruence-theorem-integers` | `linear-congruence-theorem-ℤ` | 249 | 249 | yes | ax ≡ b (mod m) solvable iff gcd(a,m) divides b |
| `parity-natural-numbers` | `parity is well-defined` | 83 | 83 | yes | odd 39/83, even 44/83; C1 even 58/83, C2 even 53/83 |
| `binary-sum-decompositions-natural-numbers` | `binary expansion sums to k` | 83 | 83 | yes | k = Σ (k_i · 2^i) via bit extraction |
| `cubes-natural-numbers` | `anchor break-point criterion` | 249 | 249 | yes | formula miss iff k ≥ (A+1)^(3^l) |
| `inequality-natural-numbers` | `coeff ≤ coeff_upper_bound(anchor)` | 415 | 415 | yes | coefficients stay inside the binomial digit band |
| `well-ordering-principle-natural-numbers` | `anchor extrema exist` | 1 | 1 | yes | R1∈[1,33408134995656]; R2∈[1,32207]; S3∈[1,31] |
| `squares-natural-numbers` | `iroot(rest,2)² ≤ rest` | 221 | 221 | yes | integer square root is consistent on all remainder digits |

## Insight battery (Phases A–D, tier-matched random controls)

| Phase | Module | Test | significant | detail |
|---|---|---|---|---|
| A | `pigeonhole-principle` | `pigeonhole on (C1,C2)` | no | unique pairs 16/83; random min/mean/max 13/16.3/19 |
| A | `pigeonhole-principle` | `pigeonhole on (C2,γ3)` | no | unique pairs 24/83; random min/mean/max 21/23.9/27 |
| A | `repetitions-of-values` | `R2 mod S3 repetitions` | no | real repeats 70; random max 76, mean 72.1 |
| A | `counting` | `KS on remainder fractions` | no | d1_over_r1sq KS=0.0877 p=0.688; delta2_over_r2sq KS=0.1311 p=0.205 |
| A | `binomial-theorem-natural-numbers` | `chi-square on coefficients` | no | c1 χ²=0.22 p=0.896; c2 χ²=1.63 p=0.444 |
| B | `modular-arithmetic` | `k mod p uniformity` | yes | 1 primes reject uniformity at 1% beyond random max |
| B | `legendre-symbol` | `quadratic residue bias` | yes | 2 primes with χ² p<0.05 on (k/p); examples: [59, 73] |
| B | `standard-cyclic-rings` | `k mod N consistency` | no | coprime with N: 83/83; k≡R1³+C1R1²+D1 (mod N): 83/83 |
| C | `greatest-common-divisor-natural-numbers` | `adjacent key gcd` | no | gcd>1 on 31/82 consecutive pairs; random max 48 |
| C | `cyclic-groups` | `GLV half-width bits` | no | real mean max(k1,k2) bits 61.0; random mean 61.0 |
| C | `binary-sum-decompositions-natural-numbers` | `consecutive XOR popcount` | no | mean popcount(xor) 24.3; random mean 23.9 |
| D | `geometric-sequences-rational-numbers` | `FUSED R2 relative error` | no | within ±1%: 5/17, ±3%: 12/17, ±5%: 17/17; mean rel err 2.10% |
| D | `inequality-natural-numbers` | `phase 2/3 remainder narrowing` | no | Δ2 in feasible band 64/64; D1 puzzle-bounded 64/64 |

Insights flagged significant: `k mod p uniformity`, `quadratic residue bias`.

**All checks passed: True**
