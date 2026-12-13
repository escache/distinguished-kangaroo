# C-Theory prediction — puzzle #145 (k135-calibrated)

- **Pubkey:** `03afdda497369e219a2c1c369954a930e4d3740968e5e4352475bcffce3140dae5`
- **Address:** `19GpszRNUej5yYqxXoLnbZWKew3KdVLkXg`
- **Range:** `[0x1000000000000000000000000000000000000, 0x1ffffffffffffffffffffffffffffffffffff]`

## R2 prediction

| Model | R2 |
|-------|-----|
| fused | 69,659.5 |
| linreg | 69,291.9 |
| gap15 | 69,680.6 |
| pn_weighted | 65,536.0 |
| **recommended center** | **68,669** (linreg_blend) |

Search window: **±5%** → R2 ∈ [66,177, 73,141] (6,965 values)

## Anchors

- S3 = 40, S4 = 3, S5 = 1
- γ3 candidates: [2, 3]

### Decomposed level-3 at key R2 values

- FUSED R2=69,660 → **S3=41, γ3=0, δ3=739** (anchor S3=40 — mismatch)
- blend center R2=68,669 → **S3=40, γ3=2, δ3=1469** (anchor S3=40)

### Anchor γ3 bands (S3 anchor only — can disagree with decomp above)

- anchor γ3=2: [67,200, 68,799] (contains blend center)
- anchor γ3=3: [68,800, 70,399] (miss)

Feasible lattice: 5247 R2 values [65,536, 70,782]

## C1 / C2 (post-#135 correction)

- **C1 search order:** `(0, 1, 2)` — do not prioritize C1=2
- **C2:** `0` only for N≥130

## Δ2 prediction at recommended R2

- ratio_from_135: `493,785,515`
- gap5: n/a
- range_estimate: `0`

## Phase 3 (D1 kangaroo)

- Typical R1 ≈ `323,804,463,647,824`
- Ops/slot ≈ `2^50.6`
- D1/R1² linreg center ≈ `1.0576`

## #135 lessons applied

1. FUSED under-shot #135 by 866; gap5/linreg were closer — weight gap5 higher.
2. C1=2 bias from #130 was wrong; #135 had C1=0.
3. Use ±5% R2 window at N≥140; never cap GPU export to 2 model R2 values.
4. Enumerate full γ3 bands, not just FUSED/gap5 anchors.
5. Δ2: scale #135 ratio (0.1047×R2²) as primary hint; strategic hints alone miss.
