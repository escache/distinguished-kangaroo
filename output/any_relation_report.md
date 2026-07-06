# any relation? — what actually connects

The binary literally asks **"any relation?"** Below is everything that *does* relate,
vs noise that was ruled out.

## Confirmed relationships

- **prompt**: Binary opens with ASCII "any relation?" — explicit hunt instruction
- **binary_structure**: DP11 post-x metadata (138 bits) equals trailing constant TRAILING_138
- **binary_structure**: DP11 metadata decomposes: 32b kangaroo distance + 106b suffix
- **aranyn_crypto**: Off-chain signature binds Block 1 key w and signer d (one ECDLP)
- **aranyn_crypto**: r in signature equals x-coordinate of Block 1 coinbase pubkey R
- **binary_structure**: Only DPs 6/8/10/11 carry metadata gaps (512/1024/256/138 bits); 1–5 are bare x-coords

## Strong hints (not keys themselves)

- **puzzle_tier_ladder**: DP06 walk distance (31 bits) lies in puzzle #31 key range
- **puzzle_tier_ladder**: DP08 walk distance (31 bits) lies in puzzle #31 key range
- **puzzle_tier_ladder**: DP10 walk distance (30 bits) lies in puzzle #30 key range
- **puzzle_tier_ladder**: DP11 walk distance (29 bits) lies in puzzle #29 key range
- **puzzle_target**: Trailing 138-bit value sits in puzzle #135 private-key range

## Patterns

- Distance bit-lengths [31, 31, 30, 29] sum to 121 (121); trails 138b target puzzle #135
- XOR of 4 distances = 0x55536fb

## Weak hints

- Lower 71 bits of trailing fall in puzzle #71 range (numeric only, not verified key)

## Ruled out (dead ends)

- Block 1 coinbase 50 BTC P2PK never spent — no downstream graph from w
- Signer pubkey/address has zero on-chain transactions
- Genesis pubkey ≠ Block 1 R; first spend (block 170) uses block-9 coinbase
- No on-chain signatures from w, d, or any of 160 puzzle keys (prior scans)
- No DP x-coordinate equals Block 1 R, signer P, or any puzzle pubkey x
- No pairwise DP collision recovers Block1 w, signer d, or puzzle #135 key

## How to read the ladder

```
DP06, DP08  →  distance 31 bits  →  puzzle #31 range
DP10        →  distance 30 bits  →  puzzle #30 range
DP11        →  distance 29 bits  →  puzzle #29 range
              + 106b suffix
              = 138b total tail    →  puzzle #135 range (search center)

Aranyn off-chain:  w (Block1 key) ←→ d (signer) via signature algebra
On-chain:          Block1 R unspent; signer silent; DPs are walk points not keys
```

## Actionable interpretation

The binary answers its own question: relate kangaroo walk metadata to the puzzle ladder. Walk distances encode small puzzle tiers (#29–#31 by bit-width). The 138-bit tail after DP11 encodes a #135-range search center. Aranyn ties Block 1 R to off-chain signer via algebra — not via chain spends. Recovery path: GPU ECDLP on trailing-66 window for #135 / Block1 R / signer P; merge 11 DPs with matching GPU workfiles.

Machine-readable: `output/any_relation_report.json`