# Bitcoin chain relationship map (genesis forward)

Anchored on Aranyn / Block 1 puzzle entities, scanned from block 0.

## Layer 0 — Off-chain cryptography (Aranyn)

```
Entities:
  w  = Block 1 private key (unknown)     manual ECDSA nonce k
  d  = Aranyn signer private key (unknown)
  R  = w·G  Block 1 coinbase pubkey      r = x(R) appears in DER sig
  P  = d·G  signer pubkey 03fb92f3…

Binding (one ECDLP):
  w ≡ (z/s) + (r/s)·d   (mod n)
  knowing w → d instantly, or d → w instantly
```

## Layer 1 — Genesis → early chain

- Blocks scanned: **0–200**
- Unique P2PK pubkeys in coinbases: **201**
- Blocks with >1 tx: **5**
- Spend edges observed: **5**
- Pubkey reuse (same key, multiple blocks): **1**

### First spend on chain

- Block **170**, tx `f4184fc596403b9d638783cf57adfe4c75c605f6356fbc91338530e9831e9e16`
- Spends coinbase from **block 9** (`0437cd7f8525ceed2324359c2d0ba26006d92d856a9c20fa0241106ee5a597c9` vout 0)
- Source pubkey: `0311db93e1dcdb8a016b49840f8c53bc1eb68a382e97b1482ecad7b148a6909a5c`
- **Not** genesis (block 0) and **not** Block 1 — classic Satoshi→Hal transfer

### Early pubkey reuse (wallet fingerprint)

- Pubkey `0311db93e1dcdb8a016b49840f8c53bc1eb68a382e97b1482ecad7b148a6909a5c` seen in blocks: **[9, 170, 181, 182, 183]**
- Same key mined block 9, spent at block 170, reused in later blocks
- **Distinct from Block 1 pubkey R** (Aranyn anchor appears only at block 1)

### Genesis vs Block 1 keys

- Genesis coinbase pubkey (block 0): `03678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb6`
- Block 1 / Aranyn R (block 1): `0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52`
- These are **different keys**; only Block 1 R appears in the off-chain Aranyn signature

### Block 1 (Aranyn anchor)

- Coinbase tx: `0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098`
- Pubkey R: `0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52`
- P2PKH donation addr: `12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX` (50 txs, mostly unrelated donations)
- **50 BTC P2PK output: still unspent**
- Signer addr `1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E`: **0 txs**

## Layer 2 — Binary / kangaroo artifacts

- DP binary: 11 distinguished points + 138 trailing bits (`0x677c41c59a37363851bba21a2db1a8eb95`)
- Trailing value sits in **puzzle #135** range, not #71 or #138
- Lower 71 bits (`…51bba21a2db1a8eb95`) fall in puzzle #71 numeric range but are **not** the #71 key

## Layer 3 — Puzzle set (160 addresses)

- No on-chain signatures from puzzle keys, Block 1 key, or signer
- No Aranyn message / r / signer pubkey found in 160-address OP_RETURN scan
- Actionable GPU targets: #135 (pubkey known), Block 1 R, signer P

## Relationship types in graph

| Edge kind | Meaning |
|-----------|---------|
| `coinbase_mined` | block → pubkey via coinbase |
| `locks` | pubkey → UTXO (P2PK) |
| `spent_by` | UTXO consumed by tx |
| `donation_to` | external sender → Block 1 donation addr |
| `linear_binding` | w ↔ d via Aranyn signature algebra |
| `r_reuse` | Block 1 pubkey x-coord in off-chain sig |
| `value_in_puzzle_range` | trailing hint overlaps puzzle interval |

Full machine-readable graph: `output/chain_relationship_map.json`
Entity count: 1097, relation count: 1152
