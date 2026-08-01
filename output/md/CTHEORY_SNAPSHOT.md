# C-Theory Baseline Snapshot — 2026-07-05

**Purpose:** Frozen restore point before CPU/GPU pipeline iterations.  
If later changes break hunts, analysis, or exports — return here.

## Restore commands

```bash
# Option A — checkout snapshot branch
git fetch origin
git checkout cursor/ctheory-snapshot-0faf

# Option B — checkout annotated tag
git checkout snapshot/ctheory-p135-baseline-2026-07-05

# Option C — return to active dev branch (pre-snapshot)
git checkout cursor/ctheory-puzzle71-0faf
```

**Baseline commit:** `2a8b34a` — *Add C-Theory backtest on all 82 known puzzle keys*  
**PR (draft):** https://github.com/escache/distinguished-kangaroo/pull/29

---

## What this snapshot contains

| Component | Path | Status |
|-----------|------|--------|
| R-hierarchy + FUSED R2 + Wrapped CT math | `kangaroo_solver/ctheory.py` | Working |
| CPU Pollard kangaroo (partial opts) | `kangaroo_solver/kangaroo.py` | Working (slow on pure Python EC) |
| Wrapped + D1 kangaroo | `kangaroo_solver/wrapped_kangaroo.py` | Self-test passes #130 narrow band |
| Puzzle #71 analysis + LOW71 search | `analyze_ctheory_puzzle71.py` | Working |
| Puzzle #135 analysis + phase-3 probe | `analyze_ctheory_puzzle135.py` | Working |
| Backtest on 82 known keys | `backtest_ctheory.py` | Working |
| Full #135 hunt | `hunt_ctheory_puzzle135.py` | **Known broken** — see below |
| GPU export (classical full range) | `output/puzzle135_kangaroo.txt` | Working |
| Backtest report | `output/ctheory_backtest.md` | Generated |
| #135 cost report | `output/ctheory_puzzle135.md` | Generated |
| #71 verdict report | `output/ctheory_puzzle71.md` | Generated |

---

## Feasibility conclusions (frozen)

### Puzzle #135 (pubkey known) — **possible**

- Classical Pollard kangaroo: **~2^67.5** ops — not practical on CPU or 20× GPU.
- C-Theory Phase 3 (wrapped CT): **~2^28.9** ops per R1 candidate.
- Phase 2 total: **~59M** ops (trivial).
- FUSED R2 for N=135: **31341.5**; search **±3–5%** (not ±1%).
- TRAILING-derived R2 hint: **32,003** (include alongside FUSED **31,342**).
- **20× RTX 4090**, correct wrapped pipeline: **~15–45 min**, **~$25–60** cloud.
- **8-core CPU** + native EC (`coincurve`), smart ordering: **hours to days**.
- **Not guaranteed** — theory validated on solved keys only; #135 still unsolved.

### Puzzle #71 (address only, no pubkey) — **not practical**

- No Pollard kangaroo without pubkey.
- Full brute: **~2^70** address checks.
- LOW71 ±24b and C-Theory+LOW71 scans: **miss** (~16.8M keys each).
- Use address-check pipeline, not kangaroo on Q_wrap.

---

## Known issues (do not regress silently)

1. **`hunt_ctheory_puzzle135.py` freezes** — runs Phase 3 per Δ2 sample (~97M jobs).
   Correct pipeline: Phase 2 per `(R2,C2)` → Phase 3 once per R1 candidate.

2. **Ratio heuristics disproved** — do not use D1/R1² or Δ2/R2² samples
   (`delta2_samples()` lines with 0.09, 0.34, etc.).

3. **Pure Python EC is slow** — `kangaroo_solver/secp256k1.py` ~1k–10k ops/s.
   Phase 3 on CPU needs `coincurve` or libsecp256k1 for hours-not-weeks.

4. **9-hour RTX 3050 estimate** = **unwrapped** D1 kangaroo (~2^45.9), one GPU.
   **Wrapped** CT (~2^29) on 20× 4090 = **under an hour**.

5. **FUSED R2 LOO**: mean error 2.6%, only 54% within ±1% — use ±3–5% window.

---

## Backtest laws (82 solved keys)

- Cubic identity `k = R1³ + C1·R1² + D1`: **100% exact**.
- C1, C2 ∈ {0,1,2} for **N≥67**.
- `S3 = floor(2^((N-1)/27))`: **81/82 exact**.
- `log₂(R2) ≈ (N−1)/9`: mean error 0.032.
- R2 growth per +5 tiers: **~1.45–1.54×**.

---

## Cost / time reference

| Setup | Wall time | Est. cost |
|-------|-----------|-----------|
| 20× 4090, wrapped, parallel | 15–45 min | $25–60 |
| 1× 4090, wrapped, ±5% sequential | 15–30 min | $8–20 |
| 1× 3050, unwrapped D1 | 9–15 hr | $2–8 |
| 8-core CPU, coincurve, TRAILING first | 1–3 hr best case | ~$0 |
| Classical 20× 4090 full range | ~85 years | — |

---

## Planned next iterations (not in this snapshot)

- [x] Fix hunt: Phase 2 → Phase 3 (not per-Δ2) — see `cursor/ctheory-speedup-0faf`
- [x] Remove ratio samples from `delta2_samples()`
- [x] Default `r2_pct` to 0.03–0.05
- [x] RCKangaroo export for Phase 3 D1 targets (`export_ctheory_phase3.py`)
- [x] `coincurve` backend for CPU speed (`kangaroo_solver/fast_ec.py`)
- [x] Kangaroo negation map + per-process caches
- [x] Priority queue: TRAILING → FUSED ±3% → C1=0 first

---

## Quick validation after restore

```bash
python3 backtest_ctheory.py                    # should complete, write output/ctheory_backtest.md
python3 analyze_ctheory_puzzle135.py --self-test   # phase-3 D1 self-test on #130
python3 analyze_ctheory_puzzle71.py            # cost report, no hang
```

**Do not run** `hunt_ctheory_puzzle135.py` without fixes — it will appear frozen.
