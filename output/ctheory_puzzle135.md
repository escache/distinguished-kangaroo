# C-Theory Analysis — Puzzle #135

> **Superseded:** the C-Theory speedup figures below are retracted; see `output/PUZZLE_STATUS_NOTE.md`.

## Pubkey-known target (full pipeline applies)

- **Address:** `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`
- **Pubkey:** `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16`
- **Range:** `[2^134, 2^135)`
- **TRAILING_138** (in #135 range): `0x677c41c59a37363851bba21a2db1a8eb95`

## Phase 0 — S3

`S3 = floor(2^((N-1)/27))` → **31**

## Phase 1 — FUSED R2

| Metric | Value |
|--------|-------|
| FUSED R2 | **31341.5** |
| ±1% window | **31028–31654** (627 candidates) |
| R1 ≈ R2³ | **~30,784,956,784,821** (≈ 2^44.8) |

## Phase 2 — Δ2 kangaroo slots

- Slots: 627 R2 × 3 C2 = **1,881**
- Per slot: Pollard kangaroo on Δ2 ∈ [0, R2²), cost ≈ **R2 ~ 31,341** ops
- Total phase 2 (all slots): **~58,952,421** EC ops (trivial on GPU)

## Phase 3 — Wrapped CT kangaroo on D1

- Window W = 627 (R2 candidate count)
- span ≈ 3·R1·W = **5.791e+16**
- Wrapped kangaroo: **≈ 2^28.9** ops
- Unwrapped D1 kangaroo (√R1²): **≈ 2^45.9**

## vs classical

| Method | EC ops |
|--------|--------|
| Classical Pollard kangaroo | **2^67.5** |
| C-Theory (phase 2 + wrapped phase 3) | **≈ 2^28.9** |
| **Speedup** | **≈ 2^38.6×** |

## Verdict

Pubkey-known puzzle: Wrapped CT phase 3 ≈ 2^28.9 ops vs classical kangaroo 2^67.5 (unwrapped D1 kangaroo ≈ 2^45.9).

Puzzle #135 is the right tier for C-Theory: pubkey on-chain enables Phases 2–3.
Phase 3 (~2^28) is CPU/GPU-feasible; classical 2^67.5 is not.

### Run commands

```bash
python3 analyze_ctheory_puzzle135.py --self-test     # validate on solved #130
python3 analyze_ctheory_puzzle135.py --phase3      # wrapped hunt (CPU, long)
python3 hunt_puzzle135.py --full-trailing          # heuristic trailing window
python solve.py export-kangaroo --puzzle 135       # RCKangaroo full-range fallback
```
