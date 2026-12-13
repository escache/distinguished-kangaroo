# Were the puzzle keys masked from a shared value?

**Answer: no.** The solved keys do not share bits. Each puzzle key #N is an independent, full-entropy draw in `[2^(N-1), 2^N)`; there is no common 'original unmasked value' whose entropy could be recovered from the solved keys.

## Results

- **T1 prefix** — key(N) == top N bits of key(M) (N≥15): **0** hits. (Tiny-key coincidences at N≤9 excluded — a k-bit prefix matches by chance ~2^-(k-1).)
- **T2 suffix** — key(N) == low N bits of key(M) (N≥15): **0** hits.
- **T3 leading bits** — max shared leading bits across all top-aligned pairs (N≥20): observed **11** at N=22/105.
  Random-key control (200 trials): mean **12.3**, range [9, 23]. The observed value is **within** the random band (actually below the mean) — no anomaly.

## T4 — consecutive-key bit agreement (top-aligned, expect 0.50)

| N → M | bits match | of | fraction |
|-------|-----------:|---:|---------:|
| 60 → 61 | 31 | 60 | 0.52 |
| 61 → 62 | 30 | 61 | 0.49 |
| 62 → 63 | 32 | 62 | 0.52 |
| 63 → 64 | 33 | 63 | 0.52 |
| 64 → 65 | 34 | 64 | 0.53 |
| 65 → 66 | 34 | 65 | 0.52 |
| 66 → 67 | 31 | 66 | 0.47 |
| 67 → 68 | 32 | 67 | 0.48 |
| 68 → 69 | 36 | 68 | 0.53 |
| 69 → 70 | 35 | 69 | 0.51 |
| 70 → 75 | 32 | 70 | 0.46 |
| 75 → 80 | 39 | 75 | 0.52 |
| 80 → 85 | 41 | 80 | 0.51 |
| 85 → 90 | 48 | 85 | 0.56 |
| 90 → 95 | 43 | 90 | 0.48 |
| 95 → 100 | 50 | 95 | 0.53 |
| 100 → 105 | 52 | 100 | 0.52 |
| 105 → 110 | 55 | 105 | 0.52 |
| 110 → 115 | 48 | 110 | 0.44 |
| 115 → 120 | 49 | 115 | 0.43 |
| 120 → 125 | 55 | 120 | 0.46 |
| 125 → 130 | 72 | 125 | 0.58 |
| 130 → 135 | 73 | 130 | 0.56 |

Mean agreement = **0.506** ≈ 0.50 → consecutive keys are independent; knowing key(N) tells you nothing about the bits of key(N+5).

## What this means for 'the original unmasked value'

There are three ways the question could resolve, and the data picks the last one:

1. *Keys are truncations of one master secret* → T1/T2 would hit. **They don't.**
2. *Keys share low-order entropy (same RNG state advanced)* → T4 would deviate from 0.50 and T3 would exceed the control. **Neither happens.**
3. *Each key is an independent full-entropy value in its range* → exactly what all four tests show. Key #N already **is** its own unmasked value, carrying its full `N−1` bits and nothing shared with the others.

So there is no hidden 'original' entropy to recover from the decomposition or from cross-key structure. The only remaining way solved keys could leak unsolved ones is if the generator itself was weak (e.g. a small PRNG seed) — a separate test that does not rely on any relationship *between the key values*, which this rules out.
