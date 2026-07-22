# Sparse ORIG peel/grow tree

Rule: `next(prev) = 2^msb + mid + prev` (previous key as tail).

## Reverse (ORIG → 0)

```
ORIG → 0x31 (= BTC #6) → 0x11 → 0x1 → 0
```

## Forward (ORIG → overflow)

Each step nests the full previous sparse key; first step after ORIG:

```
3000000000000000000000000000000a80000000000000000000000000000031
```

Full dump: `output/sparse_key_peel_tree.txt`

## vs Bitcoin puzzles

- Sparse tree hits known puzzle key(s): [1, 6]
- peel(key n)==key(n-1) on solved BTC set: [2, 3]
- Do not treat CSV puzzle listings as sparse derivation.
