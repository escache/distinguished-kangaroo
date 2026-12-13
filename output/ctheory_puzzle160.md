# C-Theory prediction — puzzle #160 (k135-calibrated)

- **Pubkey:** `02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673`
- **Address:** `1NBC8uXJy1GiJ6drkiZa1WuKn51ps7EPTv`
- **Range:** `[0x8000000000000000000000000000000000000000, 0xffffffffffffffffffffffffffffffffffffffff]`

## R2 prediction

| Model | R2 |
|-------|-----|
| fused | 222,838.1 |
| linreg | 220,879.5 |
| pn_weighted | 208,063.8 |
| **recommended center** | **219,002** (linreg_blend) |

Search window: **±5%** → R2 ∈ [211,697, 233,979] (22,283 values)

## Anchors

- S3 = 59, S4 = 3, S5 = 1
- γ3 candidates: [2, 3]

### Decomposed level-3 at key R2 values

- FUSED R2=222,838 → **S3=60, γ3=1, δ3=3238** (anchor S3=59 — mismatch)
- blend center R2=219,002 → **S3=60, γ3=0, δ3=3002** (anchor S3=59 — mismatch)

### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)

- anchor γ3=2: [212,341, 215,821] (miss)
- anchor γ3=3: [215,822, 219,302] (contains blend center)

Feasible lattice: 16659 R2 values [208,063, 224,721]

## C1 / C2 (post-#135 correction)

- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2
- **C2:** `0` only for N≥130

## Δ2 prediction at recommended R2

- ratio_from_135: `5,022,420,401`
- gap5: n/a
- range_estimate: `0`

## Phase 3 (D1 kangaroo)

- Typical R1 ≈ `10,503,751,791,048,409`
- Ops/slot ≈ `2^55.6`
- D1/R1² linreg center ≈ `1.3600`

## #135 lessons applied

1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.
2. C1=2 bias from #130 was wrong; #135 had C1=0.
3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.
4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.
5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.
