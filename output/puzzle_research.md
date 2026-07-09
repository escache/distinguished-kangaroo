# Puzzle / ECDSA research report

## Problem split
- **A (one sig):** one scalar DOF; ECDLP on d or k
- **B (key schedule):** reverse-engineer f generating puzzle keys
- **Degrees of freedom:** 1

## Constraint graph
- Nodes: 12
- Edges: 6
- Over-constraint needs: d = f(k_1,...,k_m) with evidence, second signature same P…

## Key-sequence statistics (tier-normalized)
- Solved keys: 82 (#1..#130)
- Normalized lag-1 autocorr: **0.0196** (null mean 0.0049 ± 0.1098)
- In-range position variance: **0.0747** (null mean 0.0857)
- Interpretation: Observed tier-normalized stats fall within Monte Carlo null for independent uniform keys in declared ranges. No sequence structure detected.

### Caveats (raw metrics)
- **raw_bit_bias:** invalid across tiers — low puzzles have forced zero high bits
- **raw_concat_compression:** low ratio from zero-padding, not RNG structure
- **raw_consecutive_hamming:** artifact of increasing bit-width per puzzle #

## Hypothesis tests
- Tested: 6, passed: 1

- [fail] d = k_i (solved puzzle private key) — tested all solved keys
- [fail] k = k_i (nonce is solved puzzle key) — tested all solved keys vs Puzzle #160 pubkey
- [fail] d = a*k_i + b (|a|,|b|<=3) — affine over solved keys
- [fail] k = A + B*k_i (puzzle key as d) — signature linear with puzzle d
- [fail] puzzle pubkey verifies user ECDSA — hits: []
- [PASS] k_i bit_length == puzzle tier n — violations=0

**Conclusion:** No low-complexity bridge from solved puzzle keys to user d or k. ECDSA one-sig problem remains one ECDLP scalar.