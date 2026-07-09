# Vultr — Puzzle #135 C-Theory GPU Run

## Phase-3 paths (auto-selected per slot)

| Mode | When | Ops/slot | Runner |
|------|------|----------|--------|
| **d1_kangaroo** | **#135 (N≥130)** | **~2^47** | `export_ctheory_gpu_d1.py` + RCKangaroo |
| **wrapped_ct** | N<130 | ~2^25 | `export_ctheory_wrapped.py` + CPU parallel |

Puzzle #135 requires **GPU D1 kangaroo** on [0, R1²) — small-span Wrapped CT cannot
cover D1 at this tier.

**Solver:** `python3 solve_puzzle135.py --tier focus --workers 32` (CPU smoke only; real solve = GPU)

| Export | Status |
|--------|--------|
| `export_ctheory_gpu_d1.py` | **Use for #135** |
| `export_ctheory_wrapped.py` | Lower-tier puzzles only |
| `export_ctheory_phase3.py` | Deprecated |

---

## Confidence-backed tier selection (82-key backtest)

Validated via `validate_ctheory_confidence.py`:

| Tier | Blind R2 hit (N≥40) | N≥105 hit | Use for |
|------|---------------------|-----------|---------|
| **minimal** | — | — | $44 smoke bet (TRAILING only) |
| **focus** | 20.9% | — | **GPU production** (#135 anchors) |
| quick ±1% | 53.5% | 50% | Too narrow for high-N |
| **normal ±3%** | **67.4%** | **83.3%** | Blind backtest / CPU hunt default |
| wide ±5% | 83.7% | 100% | Maximum coverage, more slots |

- TRAILING R2=**32,003** is in normal ±3% window (30,401–32,281) but **not** quick ±1%.
- Phase-3: **d1_kangaroo** ~2^47 ops/slot; CPU 500M-step cap = **0.0003%** coverage.
- Δ2 cube-root estimate: **0%** exact at N≥100 — strategic ratio hints used instead.

```bash
# GPU production (default)
python3 export_ctheory_gpu_d1.py --tier focus

# Blind-validation export (wider R2)
python3 export_ctheory_gpu_d1.py --goal blind_backtest --max-slots 200

# Budget smoke
python3 export_ctheory_gpu_d1.py --goal budget_smoke
```

---

## Honest budget math (4× RTX 4090 @ $0.69/hr, ~3×10⁹ ops/s, 2.5× completion factor)

Assumes sequential slots across parallel GPUs (one slot per GPU at a time).

| Tier | Slots | Wall time | Cost | Notes |
|------|-------|-----------|------|-------|
| **minimal** | 1 (TRAILING prime) | ~10 hr | **~$27** | Single highest-confidence bet |
| **focus** | 96 (strategic Δ2) | ~38 days | **~$2,540** | TRAILING + S3 anchors (20.9% blind hit) |
| **normal** | ~500+ | weeks | $5k+ | FUSED ±3% (67.4% blind hit) |

CPU parallel hunt is useful for **smoke tests only** at N=135 — each D1 slot needs ~2^47
ops; a 500M-step cap covers <0.001% of one slot.

**$250 budget:** run **minimal** tier once (~$27), then widen to focus if miss.

---

## Step 1 — Deploy GPU instance

| Plan | Best for |
|------|----------|
| **4× RTX 4090 bare metal** | **Recommended** — ~$2.76/hr, honest D1 throughput |
| 4× A100 | Similar wall time, higher $/hr |
| 32 vCPU cloud | CPU smoke only — cannot finish D1 at N=135 |

---

## Step 2 — Export + run GPU D1

```bash
ssh root@YOUR_VULTR_IP
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
pip3 install coincurve

# Minimal bet (~$44)
python3 export_ctheory_gpu_d1.py --tier minimal
bash vultr/run_gpu_d1_batch.sh

# Or full focus sweep (~$1k)
python3 export_ctheory_gpu_d1.py --tier focus
bash vultr/run_gpu_d1_batch.sh
```

Environment variables:

| Var | Default | Meaning |
|-----|---------|---------|
| `TIER` | `focus` | Export tier: minimal, focus, quick, normal, wide |
| `NUM_GPUS` | `4` | Parallel GPU workers |

---

## Step 3 — Monitor

```bash
tail -f output/gpu_d1/w0.log
cat output/SOLVED.txt
python3 vultr/verify_solution.py output/SOLVED.txt
```

---

## Step 4 — Widen search if miss

```bash
python3 export_ctheory_gpu_d1.py --tier focus
bash vultr/run_gpu_d1_batch.sh
```

---

## Local test before deploy

```bash
pip install coincurve
python3 analyze_ctheory_puzzle135.py --self-test
python3 backtest_hunt_pipeline.py
python3 export_ctheory_gpu_d1.py --tier minimal
python3 diagnose_ctheory135.py
```

---

## Cost estimator

```bash
python3 -c "
from kangaroo_solver.wrapped_export import build_wrapped_slots, build_minimal_slots
from kangaroo_solver.gpu_cost import estimate_batch
for name, builder, pct in [
    ('minimal', lambda: build_minimal_slots(135), None),
    ('focus', lambda: build_wrapped_slots(135, 0.0, delta2_mode='strategic', max_slots=96), 0.0),
]:
    slots = builder()
    d1 = [s for s in slots if s.get('phase3_mode')=='d1']
    print(name, estimate_batch([s['r1'] for s in d1]))
"
```

---

## Legacy Wrapped CT (do not use for #135)

`export_ctheory_wrapped.py` + `run_wrapped_all.sh` targets N<130 where Wrapped CT spans
cover D1 (~2^25 ops/slot). At N=135, Wrapped CT window is far too small.

`vultr/setup_rckangaroo.sh` + raw D1 configs without C-Theory narrowing are deprecated.
