# Sparse key program — locked decision

**Rule:** center slides left; **new tail = previous key**; bit-length +1

```
next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev
  msb    = bit_length(prev) - 1
  center = msb - 128
```

## Process

1. Center marker (`0x38`) sits GAP=128 bits below the MSB.
2. Each step: MSB and center move **one bit left**.
3. **New tail = the entire previous key** (nested under the new structure).
4. Bit-length grows by **+1**.

```
LEFT (MSB)                              RIGHT (LSB)

ORIG:   [1 @ 252] .... [0x38 @ 124] .... [0x31]
NEXT:   [1 @ 253] ... [0x38 @ 125] .... [===== entire ORIG =====]
 +2:    [1 @ 254] .. [0x38 @ 126] .... [===== entire NEXT =====]
```

## Next key after ORIG

- bit_length: 254 (ORIG was 253, +1)
- popcount: 8
- hex: `3000000000000000000000000000000a80000000000000000000000000000031`
- pubkey: `02aaa129145dcb9a616136a7577c8227a2e4bbc9bcac198398c838a077f72a8c2d`

## Chain

| step | bits | pop | key (short) |
|------|------|-----|-------------|
| ORIG | 253 | 7 | `100000000000000000…0000000031` |
| +1 | 254 | 8 | `300000000000000000…0000000031` |
| +2 | 255 | 9 | `700000000000000000…0000000031` |
| +3 | 256 | 11 | `f00000000000000000…0000000031` |

