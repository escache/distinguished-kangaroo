# C-Theory prediction — puzzle #150 (k135-calibrated)

- **Pubkey:** `03137807790ea7dc6e97901c2bc87411f45ed74a5629315c4e4b03a0a102250c49`
- **Address:** `1MUJSJYtGPVGkBCTqGspnxyHahpt5Te8jy`
- **Range:** `[0x20000000000000000000000000000000000000, 0x3fffffffffffffffffffffffffffffffffffff]`

## R2 prediction

| Model | R2 |
|-------|-----|
| fused | 102,927.8 |
| linreg | 101,978.1 |
| gap15 | 104,713.4 |
| pn_weighted | 96,320.5 |
| **recommended center** | **101,179** (linreg_blend) |

Search window: **±5%** → R2 ∈ [97,781, 108,073] (10,293 values)

## Anchors

- S3 = 45, S4 = 3, S5 = 1
- γ3 candidates: [2, 3]

### Decomposed level-3 at key R2 values

- FUSED R2=102,928 → **S3=46, γ3=2, δ3=1360** (anchor S3=45 — mismatch)
- blend center R2=101,179 → **S3=46, γ3=1, δ3=1727** (anchor S3=45 — mismatch)

### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)

- anchor γ3=2: [95,175, 97,199] (miss)
- anchor γ3=3: [97,200, 99,224] (miss)

Feasible lattice: 7712 R2 values [96,320, 104,031]

## C1 / C2 (post-#135 correction)

- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2
- **C2:** `0` only for N≥130

## Δ2 prediction at recommended R2

- ratio_from_135: `1,072,007,110`
- gap5: n/a
- range_estimate: `0`

## Phase 3 (D1 kangaroo)

- Typical R1 ≈ `1,035,789,723,165,449`
- Ops/slot ≈ `2^52.3`
- D1/R1² linreg center ≈ `1.1584`

## #135 lessons applied

1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.
2. C1=2 bias from #130 was wrong; #135 had C1=0.
3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.
4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.
5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.
