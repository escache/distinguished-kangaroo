# Puzzle #135 — GPU kangaroo playbook

Best general BTC recovery target in this repo: **~13.5 BTC**, pubkey exposed, ~**2^67.5** Pollard kangaroo work.

## Target

| Field | Value |
|-------|--------|
| Puzzle | **#135** |
| Range | `0x4000000000000000000000000000000000` .. `0x7fffffffffffffffffffffffffffffffff` |
| Address | `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` |
| Pubkey | `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16` |
| Balance | ~13.5 BTC (verify on-chain before spending effort) |

## Why #135 here

- Trailing **138 bits** from `data/original_binary_input.txt` decode to  
  `0x677c41c59a37363851bba21a2db1a8eb95` (**135 bits**) — inside puzzle **#135** range, not #138.
- The binary file holds **11 distinguished points** (partial kangaroo walk); merge with GPU workfiles if from the same job.

## Step 1 — Export config (done)

`output/puzzle135_kangaroo.txt`:

```
4000000000000000000000000000000000
7fffffffffffffffffffffffffffffffff
02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

Regenerate:

```bash
python solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt
python solve.py parse data/original_binary_input.txt   # → output/dp_set_for_merge.txt
```

## Step 2 — RCKangaroo (recommended)

Clone [RCKangaroo](https://github.com/RetiredC/RCKangaroo) on a machine with NVIDIA GPU.

```bash
# Full #135 range (~2^67.5 group ops; competitive — expect days–weeks on 1×4090)
./rckangaroo -gpu -range 0x4000000000000000000000000000000000 \
  0x7fffffffffffffffffffffffffffffffff \
  -pub 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

Optional **trailing-centered window** (if you believe the binary tail is a range hint):

```bash
# ~2^66 window centered on trailing metadata (heuristic only)
python3 -c "
from kangaroo_solver.block1 import trailing_bit_range
lo, hi = trailing_bit_range(66)
print(hex(lo)); print(hex(hi))
"
# Feed lo/hi to -range instead of full interval
```

## Step 3 — JeanLucPons Kangaroo (alternative)

```bash
git clone https://github.com/JeanLucPons/Kangaroo
cd Kangaroo
# Build with CUDA
./kangaroo -gpu -d 20 -w puzzle135.work ../output/puzzle135_kangaroo.txt
```

`-d` = distinguished point power (e.g. 20 → DP every ~2^20 steps). Increase for less RAM, decrease for faster collision detection.

## Step 4 — Merge distinguished points

Your parsed set: `output/dp_set_for_merge.txt` (11 x-coords, 4 distances).

JeanLucPons format uses **work files** from tame and wild herds. Collision needs **same x** from opposite herds with distance metadata.

1. Run GPU kangaroo until both herds produce `.work` / DP files.
2. Compare x-coordinates against `dp_set_for_merge.txt`.
3. On match: `private_key = range_min + tame_dist - wild_dist (mod n)` with `range_min = 0x4000…`.

Re-check classification:

```bash
python solve.py classify data/original_binary_input.txt --puzzle 135
python solve.py solve data/original_binary_input.txt --puzzle 135
```

## Step 5 — Spend safely

When you find the key:

1. **Do not** broadcast to public mempool first (bots frontrun puzzle solves).
2. Use **private relay** (e.g. MARA Slipstream, Ocean, or mine your own block).
3. Send to a fresh wallet you control.

## C-Theory path (confidence-validated)

Backtest on 82 solved keys (`output/ctheory_confidence_report.md`):

| Parameter | Validated value |
|-----------|-----------------|
| R2 window (blind) | **±3%** normal tier (67% hit) |
| R2 window (GPU) | **focus** anchors + TRAILING R2=32,003 |
| Phase-3 mode | **d1_kangaroo** (~2^47 ops/slot) |
| CPU hunt tier | `normal` (default in `hunt_ctheory_puzzle135.py`) |

```bash
# Export GPU D1 slots (focus = production default)
python3 export_ctheory_gpu_d1.py --tier focus

# CPU smoke hunt (enumerates Δ2 hints only at N=135)
python3 hunt_ctheory_puzzle135.py --tier normal --workers 32
```

---

## Difficulty comparison

| Target | Work | Prize | Pubkey |
|--------|------|-------|--------|
| **#135** | ~2^67.5 | 13.5 BTC | yes |
| #140 | ~2^70 | 14.0 BTC | yes |
| #71 | ~2^71 brute | 7.1 BTC | no |
| Block 1 / Aranyn | ~2^128 | 50 BTC (unspendable P2PK) | yes (different puzzle) |

## Realistic expectations

- #135 is **actively hunted**; RCKangaroo has solved #125, #130 class puzzles.
- One RTX 4090 ≈ **billions of ops/s** — plan for **long runs** or **many GPUs**.
- The DP binary **alone** does not solve the puzzle; it only helps if it overlaps a live GPU collision.
