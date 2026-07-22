# Sparse key — kill one bit, next bit := prev MSB

## Bit operation

```
kill one bit
the NEXT bit := first MSB of previous key  (always 1)
```

Applied to two streams in parallel:

| stream | kill | next bit becomes prev MSB |
|--------|------|---------------------------|
| MSB    | `msb` | `msb+1 := 1` |
| center (`0x38`) | `mid_lo = center+3` | `mid_hi+1 := 1` |

Tail `0x31` (= Bitcoin key **#6**) stays put. Bit-length **+1**.

## Example at t=70

```
prev bits: [0, 4, 5, 73, 74, 75, 198]
kill:      [73, 198]
born:      [76, 199]   # each is 'next bit' after a kill, value = prev MSB
next bits: [0, 4, 5, 74, 75, 76, 199]
```

## ORIG / next

```
ORIG = 2^252 + 0x38·2^124 + key#6
```

After ORIG, nest full previous key as tail:

- next: `3000000000000000000000000000000a80000000000000000000000000000031`
- pubkey: `02aaa129145dcb9a616136a7577c8227a2e4bbc9bcac198398c838a077f72a8c2d`
