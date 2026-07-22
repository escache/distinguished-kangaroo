# Sparse key program — locked decision

**Rule:** grow-from-right (center slides left, tail reasserted, +1 bit)

```
key(t) = 2^(128+t) + 0x38·2^t + 0x31
key(t+1) = 2·key(t) − 0x31
```

## Process

1. **Center marker** (`0x38` block) starts at the **right** (LSB, `t=0`).
2. Each step it moves **one bit left** (toward MSB).
3. Moving left **reasserts tail `0x31`** on the right.
4. Bit-length grows by **+1**.
5. **ORIG** = `key(124)` (253 bits).
6. **Next key** = `key(125)` (254 bits).

```
bit index →  high (LEFT) .............................. low (RIGHT)

t=0     [MSB@128] ........ [0x38@0]  overlap/create tail 0x31
t=1     [MSB@129] ....... [0x38@1] ................. 0x31
t=2     [MSB@130] ...... [0x38@2] .................. 0x31
  …
t=124   [MSB@252] .... [0x38@124] ................ 0x31  ← ORIG
t=125   [MSB@253] ... [0x38@125] ................ 0x31  ← NEXT
```

## Next key after ORIG

- t = 125
- bit_length = 254 (+1 from ORIG)
- center_low_bit = 125
- hex: `2000000000000000000000000000000700000000000000000000000000000031`
- pubkey: `03792cde12e19bf2f9076c802ed6990e8c2fd74e4ca45cb03fb6ec68484a478eca`

## Checkpoints

| t | bits | center@ | msb@ | key (short) |
|---|------|---------|------|-------------|
| 0 | 129 | 0 | 128 | `0000000000000000…00000069` |
| 1 | 130 | 1 | 129 | `0000000000000000…000000a1` |
| 2 | 131 | 2 | 130 | `0000000000000000…00000111` |
| 10 | 139 | 10 | 138 | `0000000000000000…0000e031` |
| 50 | 179 | 50 | 178 | `0000000000000000…00000031` |
| 100 | 229 | 100 | 228 | `0000001000000000…00000031` |
| 124 | 253 | 124 | 252 | `1000000000000000…00000031` ← ORIG |
| 125 | 254 | 125 | 253 | `2000000000000000…00000031` ← NEXT |
| 126 | 255 | 126 | 254 | `4000000000000000…00000031` |
| 127 | 256 | 127 | 255 | `8000000000000000…00000031` |

