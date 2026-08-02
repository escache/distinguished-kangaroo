# C-Theory Phase A+B run — 2026-08-02

## Phase A (validation)

| Step | Result |
|------|--------|
| `backtest_ctheory.py` | 82/82 identity; FUSED ±1% = 54% |
| `backtest_all_keys_slots.py --min-n 105` | LOO honest; slot coords uniform-random |
| `analyze_search_narrowing.py` | narrow = 1,195 R₂ → 96 export slots |
| `analyze_d1_narrowing.py` | `two_phase_high_n` ~54% D₁ width cut |
| `diagnose_ctheory135.py` | Math OK #130; #135 needs GPU D₁ |
| `validate_ctheory_math.py` | ALL CHECKS PASSED |
| `pytest` (28 tests) | 28 passed |

## Phase B (exports)

### Narrow (production default) — `output/ctheory_gpu_d1/manifest.json`

- Tier: `narrow` / `two_phase_high_n` phase 1
- Slots: **96**
- R₂ range: **31,029 – 31,124** (FUSED-centered)
- Gate: **ok**
- **Does NOT contain true R₂ = 32,207**

### Focus — `output/ctheory_gpu_d1_focus/manifest.json`

- Slots: **96**
- R₂ range: **31,341 – 32,031**
- **Does NOT contain true R₂ = 32,207**

### Lattice (full feasible R₂) — `output/ctheory_gpu_d1_lattice50k/manifest.json`

```bash
python3 export_ctheory_gpu_d1.py --tier lattice --max-slots 50000 --max-delta2 1 \
  -o output/ctheory_gpu_d1_lattice50k
```

- Slots: **21,861** (all **2,429** feasible R₂ values)
- R₂ range: **30,339 – 32,767**
- **Contains true R₂ = 32,207** (FUSED rank 1,732)
- Gate: **ok**
- Est. wall: ~17,129 h on 4×4090 (full run — audit manifest before spend)

## k135 calibration (from `puzzle_targets.csv`)

| Field | Value |
|-------|-------|
| True R₂ | **32,207** |
| FUSED R₂ | 31,341 (2.7% off) |
| TRAILING R₂ | 32,003 (metadata only) |
| FUSED rank of true R₂ | **1,732 / 2,429** |
| In FUSED ±3% window? | Yes (30,401 – 32,282) |
| In 96-slot narrow/focus? | **No** |

## Honest recommendation

1. **Actually solve #135:** plain kangaroo `solve.py export-kangaroo --puzzle 135`
2. **C-Theory with coverage of true R₂:** use lattice export above (21k slots), not 96-slot narrow
3. **Before GPU:** `bash vultr/benchmark_gpu.sh`; build Rust `kangaroo_fast` base

## Commands to reproduce

```bash
python3 backtest_ctheory.py
python3 backtest_all_keys_slots.py --min-n 105
python3 scripts/compose_gpu_hunt_stack.py --tier narrow --d1-preset two_phase_high_n -o output/ctheory_gpu_d1
python3 scripts/gate_unified_hunt.py --manifest output/ctheory_gpu_d1/manifest.json
python3 export_ctheory_gpu_d1.py --tier lattice --max-slots 50000 --max-delta2 1 -o output/ctheory_gpu_d1_lattice50k
```
