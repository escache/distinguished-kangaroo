# Puzzle #137 — hierarchical search breakdown

Goal: decompose the hunt into **waves** with honest GPU-hour costs.
Use **decomposed** `(S3, γ3)` from `decompose_level3(R2)` — the deterministic
S3 anchor (37435) can disagree with the true decomposition near band edges.

## Dimension ladder (what is free vs expensive)

| Level | Variable | Domain | #140 status |
|-------|----------|--------|-------------|
| 0 | Puzzle range | 2^139 | fixed |
| 1 | S4, S5 | deterministic | S4=3, S5=1 |
| 2 | S3 anchor | floor(2^((N-1)/27)) | anchor=35; **decomp may be 36** |
| 3 | R2 | feasible lattice | **3,571** values |
| 4 | C2 | {0,1,2} | **0 only** (N≥130) |
| 5 | Δ2 | [0, R2²) per R2 | ~2^30.4; **empirically uniform**; strategic hints cover ~6.1e-08 — not a narrowing |
| 6 | C1 | {0,1,2} | try **0 first** (#135 lesson) |
| 7 | D1 | [0, R1²) kangaroo | **~2^47** ops/slot (narrow preset: ~2^46) |

## Critical #140 correction

- **FUSED R2** = 37,434.9 → decomposes as **S3=33, γ3=1, δ3=409**
- Blend center R2≈36,983 is **rank 904** (1.2073% from FUSED) and decomposes as **S3=33, γ3=0, δ3=1046** — not γ3=3.
- Anchor-band `iter_r2_from_g3_band(S3=35, γ3=3)` overlaps this blend center but that is the
  **wrong** γ3 for the integer decomposition. Filter by `decompose_level3`, not anchor bands.

## Decomposed (S3, γ3) groups in feasible lattice

| S3 | γ3 | R2 count | Notes |
|----|----|---------:|-------|
| 32 | 2 | 449 |  |
| 32 | 3 | 97 |  |
| 33 | 0 | 1,089 |  |
| 33 | 1 | 1,089 | FUSED lands here |
| 33 | 2 | 110 |  |

Full lattice: **2,834** R2 → naive (R2×C1) = **8,502** slots

## R2 narrowing presets (LOO on N≥75)

| Preset | R2 count | LOO |
|--------|----------|-----|
| `full` | 2,834 | 13/13 (100.0%) |
| `drop_g3_3` | 2,737 | 11/13 (84.6%) |
| `gamma3_seq` | 1,648 | 10/13 (76.9%) |
| `fused_3pct` | 1,913 | 9/13 (69.2%) |
| `fused_1pct` | 749 | 4/13 (30.8%) |
| `gamma3_1` | 1,089 | 3/13 (23.1%) |
| `two_phase` | 859 | 7/13 (53.8%) |

## Wave tiers (C1=0, strategic Δ2, D1 narrow preset)

| Wave | R2 | Slots | GPU-hours | 96-GPU days | Est. cost @ $0.50/GPU-h |
|------|---:|------:|----------:|------------:|------------------------:|
| W1 — FUSED exact (1 R2) | 1 | 85 | 125 | 0.1 | $62 |
| W2 — FUSED±0.5% | 375 | 31,875 | 46,695 | 20.3 | $23,347 |
| W3 — FUSED±1% | 749 | 63,665 | 93,272 | 40.5 | $46,636 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0 | 0.0 | $0 |
| W5 — decomp γ3=2 (sequence prior) | 559 | 47,430 | 62,563 | 27.2 | $31,282 |
| W6 — narrow two_phase preset | 859 | 73,015 | 107,793 | 46.8 | $53,897 |
| W7 — full feasible lattice | 2,834 | 240,809 | 335,814 | 145.8 | $167,907 |

### Same waves with **5 Δ2 hints/R2** cap (aggressive narrowing)

| Wave | Slots | GPU-hours | 96-GPU days |
|------|------:|----------:|------------:|
| W1 — FUSED exact (1 R2) | 5 | 7 | 0.0 |
| W2 — FUSED±0.5% | 1,875 | 2,747 | 1.2 |
| W3 — FUSED±1% | 3,745 | 5,487 | 2.4 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0.0 |
| W5 — decomp γ3=2 (sequence prior) | 2,790 | 3,680 | 1.6 |

## Δ2 coverage & honest odds

With Δ2 empirically uniform conditional on R2, discrete hints cover only their literal fraction of the Δ2 domain. Probabilities below use the wave's representative R2² and the full lattice size.

| Wave | R2 count | Hints/slots | Δ2 coverage per R2 | P(true (R2,Δ2) in wave \| Δ2 uniform) |
|------|---------:|------------:|-------------------:|-----------------------------------------:|
| W1 — FUSED exact (1 R2) | 1 | 85 | 6.07e-08 | 2.14e-11 |
| W2 — FUSED±0.5% | 375 | 31,875 | 6.07e-08 | 8.03e-09 |
| W3 — FUSED±1% | 749 | 63,665 | 6.07e-08 | 1.60e-08 |
| W4 — decomp S3=36 γ3=0 (FUSED neighborhood) | 0 | 0 | 0.00e+00 | 0.00e+00 |
| W5 — decomp γ3=2 (sequence prior) | 559 | 47,430 | 6.50e-08 | 1.28e-08 |
| W6 — narrow two_phase preset | 859 | 73,015 | 6.04e-08 | 1.83e-08 |
| W7 — full feasible lattice | 2,834 | 240,809 | 6.27e-08 | 6.27e-08 |

**Baseline:** plain interval kangaroo = **2^69.06 ops** and **12,180,707 GPU-hours** at 14e9 ops/GPU-s (honest floor).
Naive C-Theory Δ2 enumeration ≈ **2^89.80 ops** (lattice size × representative R2² × 2^47.95 D1 ops).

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
