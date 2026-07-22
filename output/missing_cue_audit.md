# Missing cue audit

You **have** Q and cues. The gap is the **kangaroo job binding** — which `(k1, Q)` produced the 11 DPs.

## Q catalog (already in repo)

| Target | Q (prefix) | Range |
|--------|------------|-------|
| block1_w | `0296b538e853519c726a…` | ~2^66 |
| signer_d | `03fb92f331409229835e…` | ~2^66 |
| puzzle135_full | `02145d2611c823a396ef…` | ~2^135 |
| puzzle135_d1_trailing | `0359b128616d4ecd0ecc…` | ~2^90 |
| puzzle135_d1_fused_0 | `030ec52bafea48ce21e5…` | ~2^90 |

## Cue catalog

- **prompt**: `any relation?` — hunt instruction
- **TRAILING_138**: `0x677c41c59a37363851bba21a2db1a8eb95` — #135-range search center
- **dist32**: `0x19df1071` — DP11 distance = high 32b of TRAILING
- **rest106**: `0x19a37363851bba21a2db1a8eb95` — #105-range suffix (≠ k105)
- **LOW71**: `0x51bba21a2db1a8eb95` — #71-range low bits
- **xor_distances**: `0x55536fb` — XOR of 4 DP walk distances
- **tier_ladder**: `[31, 31, 30, 29]` — DP dist bit-widths → #29–#31
- **aranyn_linear**: `w ≡ A + B·d` — one ECDLP → both keys
- **metadata_gaps**: `512/1024/256/138` — 2^9/2^10/2^8 tier encoding

## Classification (the missing bridge)

| Target | Tame | Wild | Unknown |
|--------|------|------|---------|
| block1_trailing | 0 | 0 | 11 |
| puzzle135 | 0 | 0 | 11 |

Wild-path hits (Q + dist·G): **0**
Pairwise collision hits: **0** (72 combinations)

## Verdict

**Not missing:** Q, TRAILING, tier ladder, Aranyn binding.

**Missing:** the opposite-herd DP set (GPU workfile) **or** the correct `(k1, Q)` that makes these 11 points lie on tame/wild paths.

Run GPU D1 minimal (FUSED r2≈31341) or trailing-66 on block1 R; merge returned workfiles with output/dp_set_for_merge.txt. Algebraic closure is not in the static corpus — ECDLP completion required.

Machine-readable: `output/missing_cue_audit.json`