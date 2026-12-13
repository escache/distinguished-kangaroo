# Linear-generator test over the early-2009 key set

Claim tested: the early-2009 keys (and the nonces of their spends) came out of a counter or linear generator, which leaves α·k_i + β·k_j + γ ≡ 0 (mod n) with small coefficients.

the relation is checkable as α·P_i + β·P_j + γ·G == ∞ on public points.

## Point set

- 345 distinct points
- 205 early coinbase pubkeys
- 102 ECDSA nonce points from early coinbase spends (both parities)

## Search

- Pair selection: focus (same-wallet nonce/pubkey pairs + Block 1 against every point)
- Coefficients: ±1..64 on both sides
- γ table: 2^20 contiguous (1,049,058 entries)
- Point pairs: 446
- Coefficient combinations: 7,307,264 in 411.5s

## Result

- 51 early coinbase signatures, all `r` values distinct (no reused nonce)
No pair in the early-2009 point set satisfies a small-coefficient linear relation, and no point is a small multiple of G. The keys and the nonces of their spends behave as independent draws over the searched coefficient and offset bounds.

If a relation is found: a relation among coinbase keys reduces the whole set to one ECDLP; a relation among nonce points hands over the signer key directly.

Machine-readable: `output/early_key_relations_focus.json`
