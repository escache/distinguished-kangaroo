# Creative theories — solved puzzle keys

Corpus: **83** keys with pubkeys. **13** theories tested. Regenerate: `python3 scripts/run_creative_theories.py`.

## Ranked theories

| Rank | Theory | score | sig | detail |
|---|---|---|---|---|
| 1 | Digital root = puzzle tier | 0.145 | no | digital-root hits 12/83 (14.5%) |
| 2 | Pubkey-x steganography | 0.006 | no | mean XOR-popcount/32 = 0.506; random 0.499 |
| 3 | Zeckendorf sparsity | 0.004 | no | weight/bits 0.4021; random 0.4061 |
| 4 | Low-discrepancy tier placement | 0.000 | no | star discrepancy 0.0747; random mean 0.0928 |
| 5 | Benford law on R1 | 0.000 | no | χ² p=0.902 on R1 first digits; random min p=0.012 |
| 6 | Taxicab cube sum k = a³ + b³ | 0.000 | no | 0 high-N taxicab reps; random max 1 |
| 7 | Polynomial in puzzle number N | 0.000 | no | LOO linear MAE 0.2387; random mean 0.2521 |
| 8 | Consecutive bit-Jaccard overlap | 0.000 | no | mean Jaccard 0.3071; random 0.3215 |
| 9 | Mersenne-adjacent keys | 0.000 | no | mean relative margin 0.4719; random 0.4847 |
| 10 | Shared CRT residue | 0.000 | no | strongest bias mod 3: residue 1 at 42.2% |
| 11 | Collatz stopping time | 0.000 | no | mean steps 395; random 408 |
| 12 | Brainwallet / BIP39 phrase schedule | 0.000 | no | 0 tier hits (n>=16); random max 0 |
| 13 | Solve-date bit encoding | 0.000 | no | date-pattern hits 0/83; mean ordinal-offset 0.0229 |

## Hypotheses and next experiments

### Digital root = puzzle tier

**Hypothesis:** Puzzle number encoded in digital root of private key.

**Result:** digital-root hits 12/83 (14.5%)

**Try next:** Try Pythagorean numerology on addresses (NumerologyAnalyzer).

### Pubkey-x steganography

**Hypothesis:** Creator embedded k-hints in low bits of pubkey x-coordinate.

**Result:** mean XOR-popcount/32 = 0.506; random 0.499

**Try next:** Test k mod 2^32 == f(x mod 2^32); GLV λ channel.

### Zeckendorf sparsity

**Hypothesis:** Private keys are sparse in Fibonacci base (φ-lattice bias).

**Result:** weight/bits 0.4021; random 0.4061

**Try next:** Compare to binary weight; golden-ratio cutting sequence.

### Low-discrepancy tier placement

**Hypothesis:** Creator placed keys on a van der Corput / Halton-style lattice in each tier.

**Result:** star discrepancy 0.0747; random mean 0.0928

**Try next:** Try Hammersley 2D (tier index, position) joint discrepancy.

### Benford law on R1

**Hypothesis:** C-Theory anchors R1 were typed or chosen with human digit bias.

**Result:** χ² p=0.902 on R1 first digits; random min p=0.012

**Try next:** Extend to R2, S3; compare to uniform-on-log scale.

### Taxicab cube sum k = a³ + b³

**Hypothesis:** Keys are sums of two cubes with small components (aesthetic number choice).

**Result:** 0 high-N taxicab reps; random max 1

**Try next:** Search a³ + b³ + c³ or signed cubes; UniMath taxicab-numbers module.

### Polynomial in puzzle number N

**Hypothesis:** Normalized key offset is predictable from tier index via low-degree poly.

**Result:** LOO linear MAE 0.2387; random mean 0.2521

**Try next:** Try quadratic N² and harmonic 1/N schedules.

### Consecutive bit-Jaccard overlap

**Hypothesis:** Keys share bit positions beyond what magnitude growth explains.

**Result:** mean Jaccard 0.3071; random 0.3215

**Try next:** XOR-delta burst analysis; sparse_key_xor_tail.py.

### Mersenne-adjacent keys

**Hypothesis:** Creator favored keys near 2^m ± 1 (perfect-number aesthetic).

**Result:** mean relative margin 0.4719; random 0.4847

**Try next:** Check 2^N - delta with small delta tied to puzzle number.

### Shared CRT residue

**Hypothesis:** All keys congruent mod a hidden composite M (nested Chinese remainder).

**Result:** strongest bias mod 3: residue 1 at 42.2%

**Try next:** Combine moduli via CRT; test k mod product of first n primes.

### Collatz stopping time

**Hypothesis:** Keys chosen for short/long 3n+1 trajectories (pure speculation).

**Result:** mean steps 395; random 408

**Try next:** Likely noise; included as a null creative control.

### Brainwallet / BIP39 phrase schedule

**Hypothesis:** k_n = SHA256('puzzle'‖n) or short BIP39 mnemonic per tier.

**Result:** 0 tier hits (n>=16); random max 0

**Try next:** Expand phrase catalog; test Electrum version bytes + full wordlist combos.

### Solve-date bit encoding

**Hypothesis:** Private key remainder encodes solve/funding calendar date.

**Result:** date-pattern hits 0/83; mean ordinal-offset 0.0229

**Try next:** Pull real block timestamps for coinbase/funding txs; test UTC hour/minute.

Significant: **none**.
