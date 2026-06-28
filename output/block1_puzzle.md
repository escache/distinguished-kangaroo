# Aranyn / Block 1 ECDLP puzzle

## Target

Find **w = dlog_G(R)** where **R** is the Block 1 coinbase P2PK pubkey:

| Form | Value |
|------|-------|
| Uncompressed | `0496b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52da7589379515d4e0a604f8141781e62294721166bf621e73a82cbf2342c858ee` |
| Compressed | `0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52` |
| P2PKH (uncomp) | `12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX` |
| Coinbase tx | `0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098` |

## Signature binding

Manual nonce **k = w** (wallet key used as nonce). Signing key **d** with **P = d·G**:

```
s·w ≡ z + r·d   (mod n)
r = x(R)
```

Verification implies **k·G = s⁻¹(z·G + r·P) = R** (confirmed).

After solving **w**:

```
d = (s·w − z) · r⁻¹ mod n
```

Signer pubkey **P**: `03fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733`

## Puzzle constants

```
r = 0x96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52
s = 0x73aace427d8715464d2d0d74631c632c754bb40e33afbf392c4f646f9d84fc7d
z = SHA256("Aranyn is backed by the wallet with private key used as manual nonce in this DER signature.")
```

## Kangaroo (JeanLucPons / RCKangaroo)

`output/block1_kangaroo.txt`:

```
range_min
range_max
compressed_pubkey
```

Default range is full secp256k1 order (~2^128 kangaroo work). **Replace range if a bit-interval is known.**

```bash
# RCKangaroo example (set a real range if you have one)
./rckangaroo -range 0x1 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364140 \
  -pub 0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52
```

## On-chain status

- Block 1 coinbase output (50 BTC): **unspent** (P2PK, not practically spendable via standard paths).
- No on-chain second signature with same **r** found.
- Distinguished points in `data/original_binary_input.txt` are walk intermediates; merge with GPU kangaroo workfiles for collision.
