# C-Theory prediction — puzzle #140 (k135-calibrated)

- **Pubkey:** `031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640`
- **Address:** `1QKBaU6WAeycb3DbKbLBkX7vJiaS8r42Xo`
- **Range:** `[0x80000000000000000000000000000000000, 0xfffffffffffffffffffffffffffffffffff]`

## R2 prediction

| Model | R2 |
|-------|-----|
| fused | 47,495.2 |
| linreg | 47,082.4 |
| gap5 | 47,621.5 |
| gap15 | 47,791.6 |
| pn_weighted | 44,590.4 |
| **recommended center** | **47,401** (gap5_k135) |

Search window: **±5%** → R2 ∈ [45,121, 49,869] (4,749 values)

## Anchors

- S3 = 35, S4 = 3, S5 = 1
- γ3 candidates: [2, 3]

### Decomposed level-3 at key R2 values

- FUSED R2=47,495 → **S3=36, γ3=0, δ3=839** (anchor S3=35 — mismatch)
- blend center R2=47,401 → **S3=36, γ3=0, δ3=745** (anchor S3=35 — mismatch)

### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)

- anchor γ3=2: [45,325, 46,549] (miss)
- anchor γ3=3: [46,550, 47,774] (contains blend center)

Feasible lattice: 3571 R2 values [44,590, 48,160]

## C1 / C2 (post-#135 correction)

- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2
- **C2:** `0` only for N≥130

## Δ2 prediction at recommended R2

- ratio_from_135: `235,283,736`
- gap5: `235,283,736`
- range_estimate: `0`

## Phase 3 (D1 kangaroo)

- Typical R1 ≈ `106,503,399,705,937`
- Ops/slot ≈ `2^49.0`
- D1/R1² linreg center ≈ `0.9568`

## #135 lessons applied

1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.
2. C1=2 bias from #130 was wrong; #135 had C1=0.
3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.
4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.
5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.
