# C-Theory Analysis — Puzzle #71

## Critical constraint: address-only target

- **Address:** `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`
- **On-chain pubkey:** none (cannot run Pollard kangaroo on Q)
- **Puzzle range:** `[2^70, 2^71)` — **~2^70** address checks for full brute
- **LOW71 anchor** (low 71 bits of TRAILING_138): `0x51bba21a2db1a8eb95`

## Phase 0 — S3 (deterministic)

`S3 = floor(2^((N-1)/27))` → **6** for N=71

## Phase 1 — FUSED R2 prediction

| Model | R2 estimate (N=71) |
|-------|---------------------|
| FUSED mean | **223.5** |
| Search window (±1%) | **221–225** (5 candidates) |

## Phase 2 — R1 from Δ2 enumeration

- Slots: 5 R2 × 3 C2 = **15**
- Per slot: Δ2 ∈ [0, R2²) — ~49,729 values per (R2,C2)
- Estimated EC work (kangaroo per slot, needs pubkey): **~3,345** ops

## Phase 3 — D1 via cubic identity (address check)

- Formula: `k = R1³ + C1·R1² + D1`, D1 ∈ [0, R1²)
- Per exact R1: up to **R1² ≈ 2^47** address checks
- With pubkey + Wrapped CT: kangaroo ≈ **2^15.0** ops
- **Practical #71 combo:** Phase 2 slots × D1 window around LOW71 anchor

## Comparison

| Method | Expected work | Feasible on CPU? |
|--------|---------------|------------------|
| Classical kangaroo (needs pubkey) | 2^35.5 ≈ 4.59e+05 | N/A — no pubkey |
| Full address brute | 2^70 ≈ 1.18e+21 | No (GPU farm) |
| LOW71 ±24b direct scan | 2^24 ≈ 1.7×10^7 | Yes (minutes) |
| C-Theory + LOW71 anchor | phase2 × (2×margin+1) | Yes if margin small |

## Verdict

Puzzle #71 is address-only (no on-chain pubkey). Phases 0–2 apply; Phase 3 kangaroo on Q_wrap is impossible — use address checks (~1,630,166,349 per R1 window) instead of ~2^15.0 kangaroo ops.

**~2^36 is NOT applicable to puzzle #71** without a pubkey. That complexity is
Pollard kangaroo on a 71-bit ECDLP interval when Q is known.

Correct address-only pipeline:

1. FUSED R2 window → enumerate (R2, C2, Δ2) → R1 candidates
2. For each R1, C1: `d1 = LOW71 − (R1³ + C1·R1²)` ± margin
3. Incremental EC + HASH160 address check on each candidate k
