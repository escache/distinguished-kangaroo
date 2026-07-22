# Sparse key — entire chain in REVERSE

## Process

```
tip = nested_next(ORIG)          # 254 bits, tail = ORIG
  ↓  nested_prev (peel)
ORIG = grow(124)                 # 253 bits, tail = key#6
  ↓  reverse_step: (k + 0x31) / 2
grow(123)
  ↓
 …
  ↓
grow(0)
  ↓  seed
key#6 = 0x31
```

Forward inverse of each grow reverse step:

```
kill one bit; next bit := prev MSB (=1)   # MSB + center streams
≡  key(t+1) = 2·key(t) − 0x31
```

## Chain (127 entries, reverse order)

| i | bits | label | key |
|---|------|-------|-----|
| 0 | 254 | tip = nested_next(ORIG)  [tail=ORIG] | `3000000000000000…00000031` |
| 1 | 253 | ORIG = grow(124)  [tail=key#6] | `1000000000000000…00000031` |
| 2 | 252 | grow(123) | `0800000000000000…00000031` |
| 3 | 251 | grow(122) | `0400000000000000…00000031` |
| 4 | 250 | grow(121) | `0200000000000000…00000031` |
| 5 | 249 | grow(120) | `0100000000000000…00000031` |
| 6 | 248 | grow(119) | `0080000000000000…00000031` |
| 7 | 247 | grow(118) | `0040000000000000…00000031` |
| … | … | … | … |
| 121 | 133 | grow(4) | `0000000000000000…000003b1` |
| 122 | 132 | grow(3) | `0000000000000000…000001f1` |
| 123 | 131 | grow(2) | `0000000000000000…00000111` |
| 124 | 130 | grow(1) | `0000000000000000…000000a1` |
| 125 | 129 | grow(0) | `0000000000000000…00000069` |
| 126 | 6 | seed = Bitcoin key #6 = 0x31 | `0000000000000000…00000031` |

Full dump: `output/sparse_key_reverse_chain.txt` / `output/sparse_key_reverse_chain.json`
