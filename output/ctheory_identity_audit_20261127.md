# C-Theory identity audit — 2026-11-27

Exact integer arithmetic. No Wolfram engine is connected in this session.
The library verifier `scripts/verify_ctheory_theorems.py --no-write` exited 0
on the current corpus of 83 solved keys. An independent binary-search cube
root, which does not call `int_cbrt`, matched `decompose_full` on all 83 keys
and rebuilt every key. The on-disk snapshot
`papers/snapshots/ctheory_arithmetic.md` still says 82 keys, because this pass
did not rewrite it.

## The identity

For every integer `n > 0`, let `r` be the greatest integer with `r³ ≤ n`.
Then

```
n = r³ + c·r² + d,    c = (n - r³) // r²,    d = (n - r³) mod r².
```

The next cube is `(r+1)³ = r³ + 3r² + 3r + 1`, so the largest remainder is
`3r² + 3r` and

```
0 ≤ d < r²,    0 ≤ c ≤ 3 + 3//r.
```

Checked at `r = 1, 2, 4, 214, 1_000_000`: the bound is equal, not merely an
upper estimate. Nested application to `r` is the same identity. Five levels
therefore round-trip for every positive integer, including every puzzle key.
A perfect score on the 83 published keys is required by the algebra. It is
not evidence that the puzzle generator prefers these digits.

## The buckets partition the interval

The integers whose second cube root equals `s` are exactly `[s⁹, (s+1)⁹ − 1]`.
Those blocks partition the positive integers, so their overlaps with a puzzle
interval `[2^(N−1), 2^N − 1]` partition that interval. Computed widths:

| Puzzle | Legal roots | Count | Covered | Interval | Largest root | Keys left in the largest root |
|---|---|---:|---|---|---:|---|
| 71 | 219–237 | 19 | 2^70 | 2^70 | 236 | 2^66 |
| 135 | 30,339–32,767 | 2,429 | 2^134 | 2^134 | 32,767 | 2^123 |
| 140 | 44,590–48,160 | 3,571 | 2^139 | 2^139 | 48,159 | 2^127 |
| 160 | 208,063–224,721 | 16,659 | 2^159 | 2^159 | 224,720 | 2^145 |

Covered equals the interval in each row. Naming the correct root would leave
the largest share above. Naming a root from the index alone is the whole list.

## What the library's own cost table says

Theorem 4 in the verifier output, which passed, prices one decomposed slot
above a plain kangaroo unless the slot list is already short. At puzzle 140
the tower is at least `2^93.39` group operations against `2^70.56` for one
interval kangaroo. The table's "prior needed" column is 23.22 bits before the
split is cheaper. The level-2 root can name at most the size of the list
above, and only after the root is known. The digits `d / r²` are what remains,
and the same verifier finds no uniformity rejection at 1% on the solved keys.

## Validation verdict

The decomposition is an exact radix notation for an integer the search already
has to name. It is valid as arithmetic. It does not remove keys from an
unsolved interval, and the passed cost checks say a search over the resulting
slots is more work than one kangaroo on the original interval.
