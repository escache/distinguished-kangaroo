# Sparse key program — derived backwards

## Working backwards

### From ORIG

```
ORIG - 2^252 - 0x38·2^124  =  0x31  =  Bitcoin puzzle #6
```

So **previous key (tail) = #6**.

```
ORIG = 2^252 + 0x38·2^124 + key#6
```

### From the 70th grow-key

```
key(t) = (key(t+1) + 0x31) / 2
```

Walking back from `grow(70)` → `grow(0)` verifies **70 steps**.
Center marker moves toward the right when going back; toward the left when going forward.
Bit-length changes by ±1 each step. Tail stays `0x31` (= key #6).

Note: Bitcoin puzzle **#70** also ends with low-6 bits `0x31` (same fingerprint).

## Process (forward)

```
LEFT (MSB)                              RIGHT (LSB)

t=0     [MSB@128] .................... [0x38@0]  tail=key#6=0x31
t=70    [MSB@198] .......... [0x38@70] ........ 0x31
t=124   [MSB@252] .... [0x38@124] ............ 0x31  ← ORIG
NEXT    [MSB@253] ... [0x38@125] .... [===== entire ORIG =====]
```

## Next key after ORIG

- hex: `3000000000000000000000000000000a80000000000000000000000000000031`
- bits: 254 (+1)
- tail: entire ORIG (nested previous key)
- pubkey: `02aaa129145dcb9a616136a7577c8227a2e4bbc9bcac198398c838a077f72a8c2d`
