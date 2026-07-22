# Sparse key investigation

## Confirmed

- `ORIG = 2^252 + 0x38·2^124 + 0x31`
- pubkey `024a6ee6cc85feb307288ee45a9a8727c44b50b05d054b3553b4ed2438e87f4ec2`
- Peel chain: `ORIG → 0x31 (BTC #6) → 0x11 → 0x1 (BTC #1) → 0`

## Ruled out for BTC consecutives

- `2^(n-1)+prev` exact: **2/69**
- low bits equal prev: **2/69**
- Mid/gap/XOR/bloom families: no unknown address hits; LOO recall ≤6/69

## Chance, not signal

- `#70` shares `low6=0x31` with `#6`: **1 actual vs ~1.19 expected**
- Range positions look uniform (mean=0.501, stdev=0.270)
- ORIG bit-window matches only at tiny `n` (sparse coincidence)

## Gap taxonomy

| class | puzzles |
|-------|---------|
| prev known, no pub | [71, 76, 81, 86, 91, 96, 101, 106, 111, 116, 121, 126, 131] |
| has pub, no prev | [135, 140, 145, 150, 155, 160] |
| both | ∅ |

Prev-tail derivation cannot reach `#135+`. Those need pubkey search.

## Conclusion

- ORIG is a real sparse bit-program; peel→#6 is verified.
- BTC puzzle privkeys behave like uniform random n-bit range secrets.
- #70 low6=0x31 is chance, not inheritance from #6/ORIG.
- No tested prev→next algebraic/XOR/frame family derives puzzle keys or addresses.
- Next productive work: either (a) treat sparse chain as its own object, or (b) kangaroo/search on pubkeyed puzzles — not more mid/gap grids on consecutives.
