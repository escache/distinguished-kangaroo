# Vultr — Puzzle #135 C-Theory GPU Run

**Fastest start (anchor ±40b, minutes on 4090):** see [`GPU_ANCHOR_QUICKSTART.md`](GPU_ANCHOR_QUICKSTART.md)

```bash
bash vultr/run_anchor_hunt.sh
# or auto on Vultr first boot: paste vultr/userdata-gpu-anchor.yaml into User Data

# Use PSCKangaroo (faster fork, concurrent mode, RAM-safe checkpoints):
# SOLVER=psckangaroo bash vultr/run_anchor_hunt.sh
```

---

## Phase-3 paths (auto-selected per slot)

| Mode | When | Ops/slot | Runner |
|------|------|----------|--------|
| **d1_kangaroo** | **#135 (N≥130)** | **~2^47** | `export_ctheory_gpu_d1.py` + RCKangaroo / `SOLVER=psckangaroo` |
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

## Honest budget math (published RTX 4090 throughput)

`vultr/setup_rckangaroo.sh` still names **Vultr RTX 4090**, but Vultr's live
catalog has no RTX 4090 or RTX 5090 plan. The 8 GKeys/s figure below is for
hardware that must be rented from another provider (for example RunPod, Vast,
or Lambda), not from Vultr.

**Throughput assumptions:**

| Parameter | Default | Source |
|-----------|---------|--------|
| Ops/s/GPU | **8×10⁹** | [RCKangaroo README](https://raw.githubusercontent.com/RetiredC/RCKangaroo/main/README.md) |
| Completion factor | **2.5×** | Playbook safety margin on √-law expected ops |
| Parallel GPUs | 4 | One slot per GPU at a time |

`export_ctheory_gpu_d1.py` prints **raw** estimates with no completion factor.
The conservative column below applies the 2.5× factor. The values are generated
from `kangaroo_solver.gpu_cost.estimate_batch`; the previous prose figures did
not reproduce from that code even before the throughput correction.

### Published throughput profiles

| GPU | Published throughput | Provider |
|-----|----------------------|----------|
| RTX 4090 | 8 GKeys/s | RCKangaroo README; rent outside Vultr |
| RTX 3090 | 4 GKeys/s | RCKangaroo README; provider pricing not modeled |

No RCKangaroo throughput figure was found for RTX 5090, A100, or H100, so they
are intentionally omitted rather than extrapolated from hardware specifications.

### Verified Vultr catalog plans

Hourly rates below are monthly price divided by 730. Empty locations mean the
plan is listed but currently unavailable.

| Plan | Hardware | Hourly | Locations | Deployable |
|------|----------|-------:|-----------|------------|
| `vcg-a16-2c-8g-2vram` | A16, 2 GB | $0.059 | ewr, ord, atl, lhr, fra, sjc, nrt, sgp, blr | yes |
| `vcg-a40-1c-5g-2vram` | A40, 2 GB | $0.075 | ewr, lax, lhr, fra, nrt, blr | yes |
| `vcg-a40-4c-20g-8vram` | A40, 8 GB | $0.288 | fra, sgp | yes |
| `vcg-a16-6c-64g-16vram` | A16, 16 GB | $0.471 | ewr, ord, atl, lhr, fra, sjc, nrt, sgp, blr | yes |
| `vcg-a16-24c-256g-64vram` | A16, 64 GB | $1.884 | ewr, ord, atl, sgp, blr | yes |
| `vbm-112c-2048gb-8-a100-gpu` | 8× A100 SXM 80 GB | $20.62 ($2.58/GPU-hr) | ewr, fra | yes |
| `vbm-112c-2048gb-8-h100-gpu` | 8× H100 | $22.02 ($2.75/GPU-hr) | none | no |
| `vbm-48c-1024gb-4-a100-gpu` | 4× A100 | $9.59 ($2.40/GPU-hr) | none | no |
| `vbm-72c-480gb-gh200-gpu` | GH200 | $2.75 | none | no |

| Tier | Slots | Raw wall | Raw cost | Conservative wall | Conservative cost | Notes |
|------|-------|----------:|----------:|------------------:|--------------------:|-------|
| **minimal** | 1 (TRAILING prime) | 1.3 hr | n/a | **3.4 hr** | n/a | Single highest-confidence bet |
| **focus** | 96 (diverse) | 135.7 hr | n/a | **14.1 days** | n/a | FUSED anchors; strategic Δ2 |
| **normal** | 500+ | 29.7 days | n/a | **74.4 days** | n/a | Wider R2 window |

For a generic single-GPU slot of exactly `2^47` operations, raw time at
8 GKeys/s is **4.9 hr**; applying the 2.5× completion factor gives **12.2 hr**.

CPU parallel hunt is useful for **smoke tests only** at N=135 — each D1 slot needs ~2^47
ops; a 500M-step cap covers <0.001% of one slot.

There is no valid Vultr dollar budget for these estimates: Vultr does not sell
the RTX 4090 hardware used for the published throughput benchmark. Obtain a
current rate from the actual provider before budgeting.

---

## Step 1 — Deploy GPU instance

| Plan | Best for |
|------|----------|
| **External RTX 4090 provider** | **Recommended** — 8 GKeys/s published benchmark |
| External RTX 3090 provider | 4 GKeys/s published benchmark |
| Vultr A16/A40 cloud GPU | Purchasable, but no RCKangaroo throughput figure |
| Vultr 8× A100 SXM bare metal | Purchasable in ewr/fra, but no RCKangaroo throughput figure |
| 32 vCPU cloud | CPU smoke only — cannot finish D1 at N=135 |

---

## Step 2 — Export + run GPU D1

```bash
ssh root@YOUR_VULTR_IP
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
pip3 install coincurve

# Minimal bet (wall estimate only; provider price is not modeled)
python3 export_ctheory_gpu_d1.py --tier minimal
bash vultr/run_gpu_d1_batch.sh

# Or full focus sweep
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
