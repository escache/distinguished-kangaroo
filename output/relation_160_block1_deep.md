# Puzzle #160 ↔ Block 1 relation search

Both puzzles are manual-nonce ECDSA signatures, so their signer keys are affine
in the two nonce keys. Every linear relation therefore reduces to
`α·w + β·k + γ ≡ 0 (mod n)`, testable on public keys alone via `α·W + β·K = −γ·G`.

## Search space

- Small-integer grid: ±1..8 (covers all rational slopes with terms ≤ 8)
- Multipliers per side: 17 (grid + powers of two, λ, signature constants, inverses)
- (α, β) pairs tested: 288
- |γ| covered: ≤ 2^20 contiguous, extended by BSGS to 2^32 (+524 structured offsets)
- Runtime: 50.2s

## Named hypotheses

- `w == d_aranyn`: ruled out
- `w == k160`: ruled out
- `w == d_user`: ruled out
- `d_aranyn == k160`: ruled out
- `d_aranyn == d_user`: ruled out
- `k160 == d_user`: ruled out

## Public-key structure (non-algebraic)

- `x160 == xblock1`: False
- `popcount(x160 ^ xblock1)`: 123
- `x160 ^ xblock1`: 0x761d88d17b7e331d8ad1e77ae505a0b46194c83b524072cab985d52d66399a21
- `(x160 - xblock1) mod p`: 0x49f37750d4de12fd76d0e4b6dd03a0b42173c8392dbf924546824b24a1f96a21
- `(x160 / xblock1) mod p`: 0xfe8aa026bd0eb816900cd6ee32a94a444381eb87a07318f02f12ac1d7402c125
- `x160 == beta·xblock1 (GLV image)`: False
- `xblock1 == beta·x160 (GLV image)`: False
- `sha256(xblock1) == x160`: False
- `sha256(x160) == xblock1`: False
- `byte-reverse(xblock1) == x160`: False

## Result

No linear relation α·w + β·k + γ ≡ 0 exists within the searched space. The two ECDLPs remain independent; #160 and Block 1 must be solved separately.

Machine-readable: `output/relation_160_block1_deep.json`
