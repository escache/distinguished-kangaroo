# Set-bit / Hamming audit (C-Theory corpus)

Tests whether Hamming weight or active-bit patterns support creator-protocol
or search narrowing beyond Tier II heuristics.

## Popcount(k) — full corpus

- Keys: **82**
- `popcount(k)` mean: **22.8** (expect ≈ N/2)
- Mean |pop − N/2|: **2.13** bits
- Outliers |z|>2: **1** [48]
- TRAILING popcount: **68/135** (50.4%)

## High-N (N≥105)

- Mean pop(k): **59**
- `corr(D₁/R₁², popcount(D₁))`: **0.323** (weak if |r|<0.5)

## LOO narrowing tests (N≥67)

| Test | LOO | Verdict |
|------|-----|---------|
| pop(D₁) ±15% band | 5/16 | falsified |
| CLI fingerprint exact (N≥67) | 0/16 | unique |
| D₁ low-16 mask in train | 0/16 | fingerprint only |

## CLI fingerprint clustering (spent puzzle keys)

- Solved keys fingerprinted: **82**
- Unique CLI tuples (82 keys): **82** (**1.0** keys/fp)
- Collisions: **none** — each solved key has distinct CLI+set-bit fingerprint

## TRAILING vs solved keys

- Hamming(TRAILING, k) range: **60–75** (mean **66**)
- TRAILING in #135 range: **True** | is k135: **False**

## Tier verdicts

- Popcount bias (creator protocol): **falsified**
- pop(D₁) band narrowing: **falsified**
- CLI fingerprint for clustering: **Tier II** (unique per key)
- Block height → bit index: **Tier III falsified** (see `output/early_spent_encoding_trace.md`)

## Recommended use

1. **Do not** narrow D1 by popcount — LOO too weak.
2. **Do** attach `CLI + pop_d1 + mask_lo16` to BEC manifests for audit clustering.
3. **Revisit** TRAILING Hamming if a candidate k is found (distance baseline above).
4. **Creator protocol:** needs #131+ solves; watch anchor exactness + Σ(N) tightening, not popcount.
