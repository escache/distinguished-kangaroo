# BIP32 / chain-code / GLV probe

Diagram: [`papers/figures/fig_bip32_mask_chaincode_glv.svg`](../papers/figures/fig_bip32_mask_chaincode_glv.svg)

- Solved keys loaded: **82** (bits 1–130)
- Same-key re-mask overlaps: **158/3321**
- Even lower limbs: **44/82**
- Bit density (width≥16): **0.4958**

## Example lower limbs

| Puzzle | `wn mod 2^(n-1)` |
|--------|------------------|
| #1 | `0x0` |
| #5 | `0x5` |
| #10 | `0x2` |
| #20 | `0x52c55` |
| #40 | `0x69ae4933d6` |
| #65 | `0xa838b13505b26867` |
| #70 | `0x149b84b6431a6c4ef1` |
| #130 | `0x13e7665705359f04f28b88cf897c603c9` |

## Tiny seed probe (chance check)

Expected random matches (all): **2.000**
Expected random matches (bits≥16): **6.10e-05**

- seed `b''` → hits [1, 2, 3, 5, 6] (≥16: none)
- seed `b'bitcoin'` → hits [1] (≥16: none)
- seed `b'k\x88\xc0\x87$z\xa2\xf0~\xe1\xc5\x95k\x8e\x1a\x9f'` → hits [1] (≥16: none)

## GLV

- k2 == 0: **81/82**
- Nontrivial: **1**

- #130: r1≈126b, r2≈127b (`r1=64381227645058417672147157304946284244`, `r2=109905518819626873709495639583004631940`)

## Verdict

Recoverable:
- wallet_key_n mod 2^(n-1) for every solved n
- confirmation that keys are distinct per puzzle
- GLV split of masked scalars (speed only)

Not recoverable from the known set alone:
- master seed
- chain code (~2^256 behind HMAC-SHA512)
- unsolved sibling wallet keys
- parent private key

