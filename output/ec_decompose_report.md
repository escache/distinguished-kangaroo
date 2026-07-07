# Elliptic Curve Decomposition vs C-Theory

## GLV self-test (secp256k1 endomorphism)

- λ = `0x5363ad4cc05c30e0a5261c028812645a122e22ea20816678df02967c1b23bd72`
- β = `0x7ae96a2b657c07106e64479eac3434e99cf0497512f58995c1396c28719501ee`
- Errors: **0** — all pass

## Two decomposition layers (not interchangeable)

| Layer | Domain | Formula | Purpose |
|-------|--------|---------|---------|
| **C-Theory** | Integer key structure | `k = R1³+C1·R1²+D1` | Puzzle search / hierarchy |
| **GLV (EC)** | Scalar mod n | `k ≡ r1 + λ·r2` | Faster `k·G` (2×128-bit muls) |
| **ECDSA linear** | Signature algebra | `w ≡ A + B·d` | Nonce recovery when d known |

## Puzzle key comparison

| N | C R1 bits | C R2 | GLV r1 bits | GLV r2 bits | c1 (GLV) | c2 (GLV) |
|---|-----------|--------|------------|-------------|----------|----------|
| 67 | 23 | 172 | 67 | 1 | `0…` | `0…` |
| 75 | 25 | 304 | 75 | 1 | `0…` | `0…` |
| 100 | 34 | 2,120 | 100 | 1 | `0…` | `0…` |
| 130 | 44 | 21,782 | 126 | 127 | `1…` | `3…` |

> GLV `r1/r2` are **not** C-Theory `R1/R2`. Same names, different math.

## Block 1 ECDSA linear decomposition

- w ≡ (z/s) + (r/s)·d  (mod n)
- A = z/s = `0x663b49f1febeba3d912a1dd7f9290a8c80e25d21d19e44808d9468f657ff823c`
- B = r/s = `0xc93e215eb8b42ba42cb02a49166e0c49c7bd2ac202a30692b47e59fbd76f4a94`
- Demo linear verify: **True**
- Knowing w (Block1 key) instantly gives signer d — no kangaroo.

## When to use which

1. **Hunt Bitcoin puzzle private keys** → C-Theory cubic (R2, C2, Δ2, C1, D1).
2. **Speed up scalar multiplication** on secp256k1 → GLV split inside libsecp256k1.
3. **Aranyn / manual-nonce signature** → linear `w = A + B·d`; solve for w if d known (or vice versa).
