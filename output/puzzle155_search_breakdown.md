# Puzzle #155 — hierarchical search breakdown

Goal: decompose the hunt into **waves** with honest GPU-hour costs.
Use **decomposed** `(S3, γ3)` from `decompose_level3(R2)` — the deterministic
S3 anchor (151745) can disagree with the true decomposition near band edges.

## Dimension ladder (what is free vs expensive)

| Level | Variable | Domain | #140 status |
|-------|----------|--------|-------------|
| 0 | Puzzle range | 2^139 | fixed |
| 1 | S4, S5 | deterministic | S4=3, S5=1 |
| 2 | S3 anchor | floor(2^((N-1)/27)) | anchor=35; **decomp may be 36** |
| 3 | R2 | feasible lattice | **3,571** values |
| 4 | C2 | {0,1,2} | **0 only** (N≥130) |
| 5 | Δ2 | [0, R2²) per R2 | ~2^34.4; **empirically uniform**; strategic hints cover ~3.7e-09 — not a narrowing |
| 6 | C1 | {0,1,2} | try **0 first** (#135 lesson) |
| 7 | D1 | [0, R1²) kangaroo | **~2^47** ops/slot (narrow preset: ~2^46) |

## Critical #140 correction

- **FUSED R2** = 151,745.4 → decomposes as **S3=53, γ3=1, δ3=59**
- Blend center R2≈148,961 is **rank 3939** (1.8349% from FUSED) and decomposes as **S3=53, γ3=0, δ3=84** — not γ3=3.
- Anchor-band `iter_r2_from_g3_band(S3=35, γ3=3)` overlaps this blend center but that is the
  **wrong** γ3 for the integer decomposition. Filter by `decompose_level3`, not anchor bands.

## Decomposed (S3, γ3) groups in feasible lattice

| S3 | γ3 | R2 count | Notes |
|----|----|---------:|-------|
| 52 | 0 | 1,747 |  |
| 52 | 1 | 2,704 |  |
| 52 | 2 | 2,704 |  |
| 52 | 3 | 157 |  |
| 53 | 0 | 2,809 |  |
| 53 | 1 | 1,214 | FUSED lands here |

Full lattice: **11,335** R2 → naive (R2×C1) = **34,005** slots

## R2 narrowing presets (LOO on N≥75)

| Preset | R2 count | LOO |
|--------|----------|-----|
| `full` | 11,335 | 13/13 (100.0%) |
| `drop_g3_3` | 11,178 | 11/13 (84.6%) |
| `gamma3_seq` | 6,622 | 10/13 (76.9%) |
| `fused_3pct` | 5,549 | 9/13 (69.2%) |
| `fused_1pct` | 2,672 | 4/13 (30.8%) |
| `gamma3_1` | 3,918 | 3/13 (23.1%) |
| `two_phase` | 4,198 | 7/13 (53.8%) |

## Wave tiers (C1=0, strategic Δ2, D1 narrow preset)

| Wave | R2 | Slots | GPU-hours | 96-GPU days | Est. cost @ $0.50/GPU-h |
|------|---:|------:|----------:|------------:|------------------------:|
| W1 — FUSED exact (1 R2) | 1 | 85 | 8,312 | 3.6 | $4,156 |
| W2 — FUSED±0.5% | 1,518 | 129,030 | 12,591,214 | 5464.9 | $6,295,607 |
| W3 — FUSED±1% | 2,672 | 227,087 | 22,078,717 | 9582.8 | $11,039,358 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0 | 0.0 | $0 |
| W5 — decomp γ3=2 (sequence prior) | 2,704 | 229,848 | 20,541,351 | 8915.5 | $10,270,676 |
| W6 — narrow two_phase preset | 4,198 | 356,805 | 33,812,607 | 14675.6 | $16,906,303 |
| W7 — full feasible lattice | 11,335 | 963,365 | 85,979,498 | 37317.5 | $42,989,749 |

### Same waves with **5 Δ2 hints/R2** cap (aggressive narrowing)

| Wave | Slots | GPU-hours | 96-GPU days |
|------|------:|----------:|------------:|
| W1 — FUSED exact (1 R2) | 5 | 489 | 0.2 |
| W2 — FUSED±0.5% | 7,590 | 740,659 | 321.5 |
| W3 — FUSED±1% | 13,360 | 1,298,941 | 563.8 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0.0 |
| W5 — decomp γ3=2 (sequence prior) | 13,520 | 1,208,272 | 524.4 |

## Δ2 coverage & honest odds

With Δ2 empirically uniform conditional on R2, discrete hints cover only their literal fraction of the Δ2 domain. Probabilities below use the wave's representative R2² and the full lattice size.

| Wave | R2 count | Hints/slots | Δ2 coverage per R2 | P(true (R2,Δ2) in wave \| Δ2 uniform) |
|------|---------:|------------:|-------------------:|-----------------------------------------:|
| W1 — FUSED exact (1 R2) | 1 | 85 | 3.69e-09 | 3.26e-13 |
| W2 — FUSED±0.5% | 1,518 | 129,030 | 3.69e-09 | 4.94e-10 |
| W3 — FUSED±1% | 2,672 | 227,087 | 3.70e-09 | 8.72e-10 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0.00e+00 | 0.00e+00 |
| W5 — decomp γ3=2 (sequence prior) | 2,704 | 229,848 | 3.91e-09 | 9.34e-10 |
| W6 — narrow two_phase preset | 4,198 | 356,805 | 3.76e-09 | 1.39e-09 |
| W7 — full feasible lattice | 11,335 | 963,365 | 3.92e-09 | 3.92e-09 |

**Baseline:** plain interval kangaroo = **2^78.06 ops** and **6,236,522,085 GPU-hours** at 14e9 ops/GPU-s (honest floor).
Naive C-Theory Δ2 enumeration ≈ **2^101.90 ops** (lattice size × representative R2² × 2^54.01 D1 ops).

## Recommended execution order

1. **W1** — single FUSED R2 and strategic Δ2 hints are a long-shot bet, not a reduction; for #140, 85 hints imply roughly 1-in-26.5M odds conditional on the correct R2.
2. If pursuing the bet, use W2/W3 or the 5-hint cap only as explicitly budgeted additional long-shot slots; their Δ2 coverage remains tiny.
3. Do not interpret W6/W7 slot totals as exhaustive coverage unless Δ2 is actually enumerated across each R2.
4. The plain-kangaroo baseline is ~2^70.5 ops for #140; C-Theory only wins if the key has predicted low-complexity Δ2 structure, which solved keys do not show.

Stack **D1 two-phase** (`high_n_minmax` then complement) per slot for ~54% width cut;
LOO 6/6 on N=105–130 calibration tier.

## What cannot be narrowed further (honest floor)

- **D1 kangaroo** ~2^47 ops/slot is the hard floor; wrapped CT is falsified at N≥105.
- **Δ2** is empirically uniform on [0, R2²); strategic hints are long-shot bets, not a search-space reduction.
- **Pubkey** does not eliminate wrong (R2, Δ2) before D1 solve — Q = P − (R1³+C1·R1²)·G still needs kangaroo.

## Budget reality ($27 RunPod balance)

At ~$0.50/GPU-h, $27 buys **~54 GPU-hours** ≈ **18 slots** on one RTX 4090.
Run **W1 on 1 GPU** (~242 GPU-h full hints) or **W1 with top-5 Δ2 hints** (~14 GPU-h).
Do not deploy 96 GPUs until a wave completes without hit.
