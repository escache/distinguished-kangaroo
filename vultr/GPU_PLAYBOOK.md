# Puzzle #135 C-Theory GPU Run

**Fastest start (anchor ±40b, minutes on any CUDA GPU):** see [`GPU_ANCHOR_QUICKSTART.md`](GPU_ANCHOR_QUICKSTART.md)

```bash
bash vultr/run_anchor_hunt.sh
# or auto on Vultr first boot: paste vultr/userdata-gpu-anchor.yaml into User Data

# PSCKangaroo: same kernel, adds -ramlimit and crash-safe checkpoints. Prefer it
# for multi-hour slots and preemptible boxes; RCKangaroo v4 turbo is faster on
# 4090/5090, where it is the better choice for short runs.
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

## Honest budget math

**Measure, don't assume** — `bash vultr/benchmark_gpu.sh` runs RCKangaroo's
benchmark mode plus PSCKangaroo on the actual box and writes measured GKeys/s
and per-tier ETAs to `output/gpu_benchmark.json`.

| Parameter | Default | Source |
|-----------|---------|--------|
| Ops/s (4090 / 5090) | **14.5 / 19.3 ×10⁹** | RCKangaroo v4 turbo kernels (upstream README) |
| Ops/s (A100 / H100) | **~5 / ~8 ×10⁹** | Estimate — **no turbo kernel**, see below |
| Completion factor | **2.5×** | Already inside `d1_kangaroo_required_ops` |

**Turbo kernels only exist for compute cap 8.9 (4090) and 12.0 (5090).** On
A100 (8.0) / H100 (9.0) RCKangaroo v4 prints `use 3.x version ... for better
performance` and falls back to the generic CUDA kernel, so datacenter cards are
not 3× a 4090 here — they are slower per card despite costing more.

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

One D1 slot is ~2^47 ops. Sequential slots across parallel GPUs:

| Tier | Slots | 1× 4090 | 8× A100 | Notes |
|------|-------|---------|---------|-------|
| **minimal** | 1 (TRAILING prime) | ~3 hr | ~1 hr | Single highest-confidence bet |
| **focus** | 96 (diverse) | ~12 days | ~4 days | FUSED ±3% + model anchors; strategic Δ2 |
| **normal** | 90,816 | ~31 yr | ~11 yr | Not a shortcut — see below |

**Unconditional floor:** with no C-Theory narrowing, #135 is 1.15·2^67 ≈ 1.7e20
ops — **~370 GPU-years on a 4090**. Past the focus tier the narrowed search
converges on that cost, so tiers wider than focus are not worth funding.

CPU parallel hunt is useful for **smoke tests only** at N=135 — each D1 slot needs ~2^47
ops; a 500M-step cap covers <0.001% of one slot.

**$250 budget:** benchmark the box (minutes), run **minimal** tier once (~$2 on a
4090, ~$13 on 8× A100 preemptible), then widen to focus if it misses.

---

## Step 1 — Deploy GPU instance

**Vultr sells no RTX 4090 or 5090** (checked against `/v2/plans-metal` and
`/v2/plans?type=vcg`, July 2026). Its only multi-GPU box is 8× A100 SXM, and
that plan is `deploy_ondemand: false` — preemptible only, so checkpoint.

| Provider / plan | $/hr | Best for |
|-----------------|------|----------|
| RunPod / Lambda **RTX 5090** | ~$1 | **Fastest per dollar** — turbo kernel, 19.3 GKeys/s |
| RunPod / Lambda **RTX 4090** | ~$0.7 | Turbo kernel, 14.5 GKeys/s |
| Vultr `vbm-112c-2048gb-8-a100-gpu` (ewr, fra) | $11.92 preemptible | Only real GPU on Vultr; no turbo kernel |
| Vultr `vcg-*` A16/A40 slices | $0.08–1.88 | Build smoke test only |
| 32 vCPU cloud | — | CPU smoke only — cannot finish D1 at N=135 |

```bash
bash runpod/deploy_gpu_bench.sh --list-only        # RunPod GPU types + $/hr
bash runpod/deploy_gpu_bench.sh                    # 5090 -> benchmark -> auto-destroy

bash vultr/deploy_gpu_anchor_api.sh --list-only    # Vultr plans + live availability
VULTR_PLAN=vbm-112c-2048gb-8-a100-gpu VULTR_REGION=ewr \
  bash vultr/deploy_gpu_anchor_api.sh              # bare metal via /v2/bare-metals
```

**Vultr GPU access is gated per account.** Every `vbm-*` GPU plan and every
`vcg-*` slice returns `Please open a support request for access to this product`
until Vultr enables it, and large plans additionally hit
`You have reached the maximum monthly fee limit for this account`. Check with
`--list-only` before planning a run.

---

## Step 2 — Export + run GPU D1

```bash
ssh root@YOUR_VULTR_IP
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
pip3 install coincurve

# Minimal bet (~$2 on 1x 4090, ~$13 on 8x A100)
python3 export_ctheory_gpu_d1.py --tier minimal
bash vultr/run_gpu_d1_batch.sh

# Or full focus sweep (~$200 on 1x 4090, ~$1.1k on 8x A100)
python3 export_ctheory_gpu_d1.py --tier focus
bash vultr/run_gpu_d1_batch.sh
```

Environment variables:

| Var | Default | Meaning |
|-----|---------|---------|
| `TIER` | `focus` | Export tier: minimal, focus, quick, normal, wide |
| `NUM_GPUS` | `4` | Parallel GPU workers |

---

## Step 2b — Benchmark before committing hours

```bash
bash vultr/benchmark_gpu.sh                 # both solvers, 120 s each
BENCH_SECS=300 SOLVERS=rckangaroo bash vultr/benchmark_gpu.sh
cat output/gpu_benchmark.json
```

Measured throughput feeds `kangaroo_solver.gpu_cost.measured_gops()`, so tier
ETAs reflect the box you are actually paying for.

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
