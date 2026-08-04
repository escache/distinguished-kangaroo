# Puzzle #150 — hierarchical search breakdown

Goal: decompose the hunt into **waves** with honest GPU-hour costs.
Use **decomposed** `(S3, γ3)` from `decompose_level3(R2)` — the deterministic
S3 anchor (102928) can disagree with the true decomposition near band edges.

## Dimension ladder (what is free vs expensive)

| Level | Variable | Domain | #140 status |
|-------|----------|--------|-------------|
| 0 | Puzzle range | 2^139 | fixed |
| 1 | S4, S5 | deterministic | S4=3, S5=1 |
| 2 | S3 anchor | floor(2^((N-1)/27)) | anchor=35; **decomp may be 36** |
| 3 | R2 | feasible lattice | **3,571** values |
| 4 | C2 | {0,1,2} | **0 only** (N≥130) |
| 5 | Δ2 | [0, R2²) per R2 | ~2^32; **~85 strategic hints/R2** |
| 6 | C1 | {0,1,2} | try **0 first** (#135 lesson) |
| 7 | D1 | [0, R1²) kangaroo | **~2^47** ops/slot (narrow preset: ~2^46) |

## Critical #140 correction

- **FUSED R2** = 102,927.8 → decomposes as **S3=46, γ3=2, δ3=1360**
- Blend center R2≈101,179 is **rank 2853** (1.6991% from FUSED) and decomposes as **S3=46, γ3=1, δ3=1727** — not γ3=3.
- Anchor-band `iter_r2_from_g3_band(S3=35, γ3=3)` overlaps this blend center but that is the
  **wrong** γ3 for the integer decomposition. Filter by `decompose_level3`, not anchor bands.

## Decomposed (S3, γ3) groups in feasible lattice

| S3 | γ3 | R2 count | Notes |
|----|----|---------:|-------|
| 45 | 2 | 880 |  |
| 45 | 3 | 136 |  |
| 46 | 0 | 2,116 |  |
| 46 | 1 | 2,116 |  |
| 46 | 2 | 2,116 | FUSED lands here |
| 46 | 3 | 139 |  |
| 47 | 0 | 209 |  |

Full lattice: **7,712** R2 → naive (R2×C1) = **23,136** slots

## R2 narrowing presets (LOO on N≥75)

| Preset | R2 count | LOO |
|--------|----------|-----|
| `full` | 7,712 | 13/13 (100.0%) |
| `drop_g3_3` | 7,437 | 11/13 (84.6%) |
| `gamma3_seq` | 5,112 | 10/13 (76.9%) |
| `fused_3pct` | 4,052 | 9/13 (69.2%) |
| `fused_1pct` | 1,920 | 4/13 (30.8%) |
| `gamma3_1` | 2,116 | 3/13 (23.1%) |
| `two_phase` | 2,251 | 7/13 (53.8%) |

## Wave tiers (C1=0, strategic Δ2, D1 narrow preset)

| Wave | R2 | Slots | GPU-hours | 96-GPU days | Est. cost @ $0.50/GPU-h |
|------|---:|------:|----------:|------------:|------------------------:|
| W1 — FUSED exact (1 R2) | 1 | 85 | 2,594 | 1.1 | $1,297 |
| W2 — FUSED±0.5% | 1,029 | 87,465 | 2,663,590 | 1156.1 | $1,331,795 |
| W3 — FUSED±1% | 2,059 | 175,015 | 5,329,474 | 2313.1 | $2,664,737 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0 | 0.0 | $0 |
| W5 — decomp γ3=2 (sequence prior) | 2,996 | 254,575 | 7,318,579 | 3176.5 | $3,659,290 |
| W6 — narrow two_phase preset | 2,251 | 191,335 | 5,788,290 | 2512.3 | $2,894,145 |
| W7 — full feasible lattice | 7,712 | 655,439 | 18,425,080 | 7997.0 | $9,212,540 |

### Same waves with **5 Δ2 hints/R2** cap (aggressive narrowing)

| Wave | Slots | GPU-hours | 96-GPU days |
|------|------:|----------:|------------:|
| W1 — FUSED exact (1 R2) | 5 | 153 | 0.1 |
| W2 — FUSED±0.5% | 5,145 | 156,682 | 68.0 |
| W3 — FUSED±1% | 10,295 | 313,498 | 136.1 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0.0 |
| W5 — decomp γ3=2 (sequence prior) | 14,975 | 430,505 | 186.9 |

## Recommended execution order

1. **W1** — single FUSED R2, all strategic Δ2 hints, C1=0 only (~85 slots, ~$120 on 96 GPUs).
2. If miss: **W2** with 5-hint cap (~2,340 slots, ~3 days on 96 GPUs).
3. If miss: expand to **W3** (FUSED±1%) or **W4** (S3=36 γ3=0 band).
4. Only run **W7** full lattice if waves 1–6 exhaust — ~$4,400 at 96 GPUs.

Stack **D1 two-phase** (`high_n_minmax` then complement) per slot for ~54% width cut;
LOO 6/6 on N=105–130 calibration tier.

## What cannot be narrowed further (honest floor)

- **D1 kangaroo** ~2^47 ops/slot is the hard floor; wrapped CT is falsified at N≥105.
- **Δ2** has no Tier-I ratio band with LOO proof at N=140; strategic hints are best-effort.
- **Pubkey** does not eliminate wrong (R2, Δ2) before D1 solve — Q = P − (R1³+C1·R1²)·G still needs kangaroo.

## Budget reality ($27 RunPod balance)

At ~$0.50/GPU-h, $27 buys **~54 GPU-hours** ≈ **18 slots** on one RTX 4090.
Run **W1 on 1 GPU** (~242 GPU-h full hints) or **W1 with top-5 Δ2 hints** (~14 GPU-h).
Do not deploy 96 GPUs until a wave completes without hit.
