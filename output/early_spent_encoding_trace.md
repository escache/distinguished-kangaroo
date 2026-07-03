# Spent 50 BTC block list — encoding analysis & spend traces

Follow-up to `output/early_50btc_spent_scan.md`.

## Important: correct block list

The list from chat (`9, 78, 235, …, 475`) **does not match** the on-chain scan.  
22 of 29 entries differ — e.g. block **300** is **unspent**; block **309** is **spent**.

**Authoritative list** (mempool.space, blocks 1–500 coinbases):

```
9, 78, 235, 268, 286, 309, 317, 320, 329, 357, 360, 361, 372, 394, 407,
413, 417, 419, 431, 433, 439, 442, 450, 461, 463, 465, 473, 490, 493
```

Both lists share only **6** blocks: `9, 78, 235, 268, 286, 407, 473`.

---

## Is the list “encoded” puzzle metadata?

Tested transforms on the **correct** 29 block heights:

| Test | Result |
|------|--------|
| Concat hex contains `TRAILING_138` or Block1 **r** | ❌ No |
| XOR of all blocks (= **241**) vs puzzle constants | ❌ No meaningful match |
| Sum mod 135 / 138 / 71 | 26 / 65 / 41 — not tier IDs |
| Decimal → ASCII (`chr(block)`) | Only block **78** → **`N`** |
| Low-byte ASCII | `.NL...........` (mostly non-printable) |
| Consecutive runs | One pair: **360–361** only |
| Diff GCD | **1** (gaps are unrelated) |
| Block height as **bit index** into **r** | **2/29** set bits: blocks **78, 235** |
| Block height as **bit index** into **TRAILING** | **1/29**: block **9** only |
| Index into r/trailing **hex strings** | No puzzle substrings |
| Direct puzzle-tier hits (71, 105, 135, 138…) | ❌ None |

**Verdict:** No strong encoding found. The “bit 9 of TRAILING is 1” and “blocks 78/235 hit bits in r” coincidences are weak (expected ~14/29 random hits for a 256-bit **r**). Treat as **natural clustering of early miner spends**, not a puzzle ciphertext.

---

## Gap structure (correct list)

| Gap type | Examples |
|----------|----------|
| First spend | Block **9** coinbase → spent block **170** (delay **161**) |
| Early cluster spends | **268** → block 586; **286** → block 524 |
| Late bulk spends | Many coinbases spent 2011+ (e.g. **78** → block 130667) |
| Tight mined clusters | **360–361**, **461/463/465**, **431/433** |

Diffs between consecutive spent blocks:
`69, 157, 33, 18, 23, 8, 3, 9, 28, 3, 1, 11, 22, 13, 6, 4, 2, 12, 2, 6, 3, 8, 11, 2, 2, 8, 17, 3`

No diff encodes ASCII puzzle text; 14/28 diffs land on `1` bits of **r** (~chance).

---

## Spend-chain traces (puzzle hex hunt)

Traced from root spend txs (BFS depth 3–6) for blocks **9, 268, 286, 360, 407, 461, 473** and scanned all **29** first-spend transactions.

| Needle | Hits |
|--------|------|
| Block1 **r** / pubkey `0296b538…` | **0** |
| Signer `03fb92f331…` | **0** |
| `TRAILING_138` hex | **0** |
| Aranyn message / z hash | **0** |
| Puzzle addresses (Block1, signer, #71, #135) | **0** |
| OP_RETURN puzzle text | **0** |

### Block 9 chain (first Bitcoin payment)

| Step | Block | Tx | Notes |
|------|------:|-----|-------|
| Coinbase | 9 | `0437cd7f…` | 50 BTC to `0311db93…` / `13KiMqUJ7…` |
| 1st spend | 170 | `f4184fc5…` | 10 BTC → `12Pg8yQN…` (`02ae1a62…`); 40 BTC change → `13KiMqUJ7…` |
| Later | 92240+ | P2PKH splits | 17 addresses in 4-hop tree; none puzzle-linked |

**Note:** Earlier summary cited `1Q2TWHE3GMdB6BsvafDvpBL5zk7udTqGWe` from a null API address field; derived P2PKH from script is `12Pg8yQNFrCoXU4hvcFUCsre9SqX9vbP9d`.

Full trees: `output/block9_spend_chain.json`, `output/early_spent_deep_trace.json`.

---

## Takeaways for Aranyn

1. **Spent early 50 BTC coinbases are unrelated keys** — no on-chain path yet to Block 1 **w** or signer **d**.
2. **Block-number list is not a reliable puzzle artifact** unless a separate proof links it; use the **correct** scan list.
3. **Actionable path:** deeper signature harvest on **spent** early coinbases (different keys) — could find weak nonces in *those* wallets, but not Aranyn’s unless keys are algebraically linked (no evidence).

---

## Files

| File | Contents |
|------|----------|
| `output/early_spent_encoding_trace.json` | Encoding stats + shallow traces |
| `output/early_spent_deep_trace.json` | Block 9 BFS + all 29 first-spend scans |
| `output/block9_spend_chain.json` | Decoded P2PK/P2PKH block-9 spend tree |
| `analyze_spent_block_encoding.py` | Re-run encoding analysis |
