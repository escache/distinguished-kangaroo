# Distinguished Kangaroo Solve Pipeline

Proper Pollard's kangaroo workflow for the Bitcoin puzzle distinguished points.

## What this does

1. **Parse** the binary distinguished-point dump (x-coordinates + distance metadata)
2. **Cross-reference** against all 160 puzzle addresses (sanity check)
3. **Classify** each DP as tame or wild relative to a puzzle target
4. **Detect collisions** (same x, opposite herds) and recover `d = k1 + tame_dist - wild_dist`
5. **Export** JeanLucPons/Kangaroo configs for GPU search when no collision exists yet

## Quick start

```bash
# Map on-chain relationships from genesis (blocks 0–N)
python map_chain_relationships.py --max-height 200
# → output/chain_relationship_map.json + .md

python solve.py block1 data/original_binary_input.txt
python solve.py export-kangaroo --block1 -o output/block1_kangaroo.txt
python solve.py solve data/original_binary_input.txt --block1

# Bitcoin puzzle #135 workflow
# 1. Parse your binary input
python solve.py parse data/original_binary_input.txt

# 2. Confirm no false puzzle-address matches
python solve.py crossref data/original_binary_input.txt

# 3. Classify DPs against puzzle #135 (first kangaroo target)
python solve.py classify data/original_binary_input.txt --puzzle 135

# 4. Attempt solve (will export GPU config if no collision found)
python solve.py solve data/original_binary_input.txt --puzzle 135

# 5. Export kangaroo config for GPU solvers
python solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt
```

## Block 1 coinbase puzzle (Aranyn)

Manual nonce **k = w** with **w·G = R** (`0296b538…`, Block 1 coinbase). Solve **w = dlog_G(R)**, then **d = (s·w − z)·r⁻¹ mod n** for the off-chain signer.

```bash
python solve.py block1                              # parse + classify + export
python solve.py export-kangaroo --block1            # GPU config only
python solve.py solve data/original_binary_input.txt --block1
python solve.py export-kangaroo --block1 --trailing-range   # optional 66-bit window on trailing metadata
```

Full-range search is ~2^128 kangaroo work. See `output/block1_puzzle.md` for constants.

## The correct solve path

Your 11 distinguished points are **walk intermediates**, not puzzle addresses.
To actually recover a private key:

```
Binary DPs  +  GPU kangaroo workfiles  →  collision (same x, tame+wild)  →  d = k1 + t - w
```

### Step A — GPU kangaroo (required for real solve)

Use [JeanLucPons/Kangaroo](https://github.com/JeanLucPons/Kangaroo) or [RCKangaroo](https://github.com/RetiredC/RCKangaroo):

```bash
# Export config (done automatically by solve.py)
python solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt

# JeanLucPons/Kangaroo example
./kangaroo-256 -gpu -d 20 -w puzzle135.work output/puzzle135_kangaroo.txt

# RCKangaroo (faster)
./rckangaroo -range 0x4000000000000000000000000000000000 0x7fffffffffffffffffffffffffffffffff \
  -pub 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

Puzzle #135 requires ~2^67.5 group operations — this needs a GPU cluster or pool.

### Step B — Collision merge

When GPU workers produce distinguished points, merge them with your parsed set.
A collision requires:

| Field | Required |
|-------|----------|
| Same x-coordinate | Yes |
| One tame + one wild | Yes |
| Both distances known | Yes |
| Target pubkey Q | Yes |

Formula (JeanLucPons convention): **`k = k1 + tame_dist - wild_dist (mod n)`**

### Step C — Verify

```python
# Automatic in solve.py — checks d*G == Q and k1 <= d <= k2
python solve.py solve merged_dps.txt --puzzle 135
```

## Kangaroo-eligible puzzles (pubkey known, unsolved)

| Puzzle | BTC | Public key prefix |
|--------|-----|-------------------|
| #135 | 13.5 | `02145d2611c823a396ef6712...` |
| #140 | 14.0 | `031f6a332d3c5c4f2de2378...` |
| #145 | 14.5 | `03afdda497369e219a2c1c3...` |
| #150 | 15.0 | `03137807790ea7dc6e97901...` |
| #155 | 15.5 | `035cd1854cae45391ca4ec4...` |
| #160 | 16.0 | `02e0a8b039282faf6fe0fd7...` |

## Current data status

From `data/original_binary_input.txt`:

- **11** valid secp256k1 x-coordinates
- **4** include distance metadata (points 6, 8, 10, 11)
- **0** internal same-x collisions
- **0** matches to any of 160 puzzle addresses

The binary alone cannot produce a key yet — it needs merging with opposite-herd DPs from a live kangaroo run.

## Layout

```
kangaroo_solver/
  block1.py         # Block 1 coinbase ECDLP target + signer recovery
  secp256k1.py      # Curve math + key recovery
  puzzle_db.py      # All 160 puzzle targets
  dp_parser.py      # Binary distinguished point parser
  collision.py      # Collision detect + classify + solve
  export.py         # Kangaroo config export
solve.py            # CLI entry point
data/
  puzzle_targets.csv
  original_binary_input.txt
```
