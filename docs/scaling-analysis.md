# Post-slot scaling analysis

This document records how **post-slot** Pollard kangaroo cost scales on the Bitcoin puzzle corpus when the full C-Theory oracle slot is already known. It complements [Kangaroo and C-Theory](../wiki/Kangaroo-and-C-Theory.md) and the retracted end-to-end speedup claims in [Evidence and claims](../wiki/Evidence-and-Claims.md).

## Scope (read this first)

The metric `min_search_ops_bits` measures work **after** an oracle provides the complete slot tuple `(r1, c1, d1, r2, c2, γ3, Δ2)` — the remaining Phase 3 D1 kangaroo on width `R1²`. It does **not** include:

- Finding the correct slot by enumeration or heuristics
- Distinguished-point collision search for tame/wild recovery
- Any claimed C-Theory narrowing that beats a plain interval kangaroo end-to-end

For unsolved puzzles, outer slot search dominates. The repository retracted claims that blind C-Theory slot enumeration beats a single-interval kangaroo on puzzle #135.

## Why `r1 ~ 2^(n/3)`

Private keys in puzzle tier `n` lie in `[2^(n-1), 2^n)`, so `k ~ 2^n`. The cubic rewrite at level 1 is:

```
k = R1³ + C1·R1² + D1
```

For large `k`, the integer cube root dominates: `R1 ≈ k^(1/3) ~ 2^(n/3)`, hence `log₂(R1) ≈ n/3`.

## Closed-form for `min_search_ops_bits`

Implementation: `kangaroo_solver/slot_scaling.py` and `d1_kangaroo_required_ops()` in `kangaroo_solver/ctheory.py`.

### Step 1 — search width

Given known `R1`, Phase 3 searches `D1 ∈ [0, R1²)`:

```
W = R1²  →  log₂(W) = 2·log₂(R1) ≈ 2n/3
```

### Step 2 — kangaroo group operations

Pollard kangaroo on width `W` expects about `2.08·√W` group operations (`kangaroo_ops`):

```
log₂(kangaroo_ops) ≈ log₂(R1) + log₂(2.08)
```

With `log₂(2.08) ≈ 1.06`, this is `≈ log₂(R1) + 1.06`.

### Step 3 — completion factor

GPU hunt playbooks apply a **2.5×** completion margin (`PLAYBOOK_COMPLETION_FACTOR`):

```
+ log₂(2.5) ≈ 1.32
```

Combined offset: `log₂(2.08) + log₂(2.5) ≈ 2.38`.

### Step 4 — hard floor

Required steps are floored at **2_000_000** operations:

```
log₂(2_000_000) ≈ 20.93
```

On the corpus, every solved key with `n ≤ 56` sits on this floor.

### Step 5 — substitute `log₂(R1) ≈ n/3`

```
min_search_ops_bits ≈ max(20.93, log₂(R1) + 2.38)
                      ≈ max(20.93, n/3 + 2.38)
```

## Reproducing the table

```bash
python3 scripts/analyze_slot_scaling.py
python3 scripts/analyze_slot_scaling.py --markdown
```

The script loads `data/puzzle_targets.csv`, prints the scaling table, and exits non-zero if floor or asymptotic checks fail.

## External datasets

JSON entries with `instant_oracle_slot` can be validated against `decompose_full()`:

```bash
python3 -m kangaroo_solver.cli validate_external tests/fixtures/external_slot_sample.json
```

Schema module: `kangaroo_solver/external_schema.py`.

## Reference values

| n | log₂(r1) | actual_min_bits | n/3 + 2.38 |
|:---:|:---:|:---:|:---:|
| 56 | 18.43 | 20.93 (floor) | 20.93 |
| 70 | 23.24 | 25.62 | 25.62 |
| 100 | 33.15 | 35.53 | 35.53 |
| 135 | 44.93 | 47.30 | 47.30 |

For `n = 160`, the post-slot projection is `≈ 160/3 + 2.38 ≈ 55.7` bits (~4.5×10¹⁶ ops) — **only** if the slot is already known.
