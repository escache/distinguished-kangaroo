# BIP39 letter+index cipher decode

Cipher `a6m5s5p6w4l5r5a5w7b3g3w6` — 12 tokens, index bases [0, 1].

| token | base-0 word | base-1 word |
|-------|-------------|-------------|
| `a6` | absorb | absent |
| `m5` | mail | maid |
| `s5` | salad | sail |
| `p6` | panda | palm |
| `w4` | wall | walk |
| `l5` | lake | lady |
| `r5` | radio | radar |
| `a5` | absent | above |
| `w7` | warfare | want |
| `b3` | badge | bacon |
| `g3` | gallery | galaxy |
| `w6` | want | walnut |

## Checksum

- phrases the cipher admits: 4096
- of those, checksum-valid: 274 (6.7%, expected ≈6.25% = 1/16)
- a 12-word phrase spends only 7 entropy bits on its final word, so 128 of the 2048 words complete any 11-word prefix: a checksum-valid final word is weak evidence, not a derivation

## Target sweep

- candidates swept: 274 (seeds: 1918, 118.08s)
- passphrases: '', '6985', 'Silent Hash', 'Time Will Tell!', 'time will tell', 'Jancsinak!', 'ARANYN SECRET'
- paths: `m/44'/0'/0'/0/0`, `m/84'/0'/0'/0/0`, `m/0'/0/0`, `m/0/0`
- puzzle mask tiers: 40–135
- targets: block1_addr_c, block1_addr_u, block1_pub, cold, hop, hub, p135, p135_pub, prestige, signer_addr, signer_pub

**Hits: 0**

No candidate reproduces any cluster address, public key, or puzzle mask, so nothing here supports the phrase being a live wallet root.
