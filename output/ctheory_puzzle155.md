# C-Theory prediction — puzzle #155 (k135-calibrated)

- **Pubkey:** `035cd1854cae45391ca4ec428cc7e6c7d9984424b954209a8eea197b9e364c05f6`
- **Address:** `1AoeP37TmHdFh8uN72fu9AqgtLrUwcv2wJ`
- **Range:** `[0x400000000000000000000000000000000000000, 0x7ffffffffffffffffffffffffffffffffffffff]`

## R2 prediction

| Model | R2 |
|-------|-----|
| fused | 151,745.4 |
| linreg | 150,082.9 |
| pn_weighted | 141,565.6 |
| **recommended center** | **148,961** (linreg_blend) |

Search window: **±5%** → R2 ∈ [144,158, 159,332] (15,175 values)

## Anchors

- S3 = 52, S4 = 3, S5 = 1
- γ3 candidates: [2, 3]

### Decomposed level-3 at key R2 values

- FUSED R2=151,745 → **S3=53, γ3=1, δ3=59** (anchor S3=52 — mismatch)
- blend center R2=148,961 → **S3=53, γ3=0, δ3=84** (anchor S3=52 — mismatch)

### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)

- anchor γ3=2: [146,016, 148,719] (miss)
- anchor γ3=3: [148,720, 151,423] (contains blend center)

Feasible lattice: 11335 R2 values [141,565, 152,899]

## C1 / C2 (post-#135 correction)

- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2
- **C2:** `0` only for N≥130

## Δ2 prediction at recommended R2

- ratio_from_135: `2,323,603,697`
- gap5: n/a
- range_estimate: `0`

## Phase 3 (D1 kangaroo)

- Typical R1 ≈ `3,305,354,486,431,378`
- Ops/slot ≈ `2^53.9`
- D1/R1² linreg center ≈ `1.2592`

## #135 lessons applied

1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.
2. C1=2 bias from #130 was wrong; #135 had C1=0.
3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.
4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.
5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.
