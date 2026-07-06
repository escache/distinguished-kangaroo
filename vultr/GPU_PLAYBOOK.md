# Vultr — Puzzle #135 C-Theory Run ($250 budget)

## Phase-3 paths (auto-selected per slot)

| Mode | When | Ops/slot | Runner |
|------|------|----------|--------|
| **d1_kangaroo** | **#135 (N≥130)** | **~2^46** | `export_ctheory_gpu_d1.py` + RCKangaroo |
| **wrapped_ct** | N<130 | ~2^25 | `export_ctheory_wrapped.py` + CPU parallel |

Puzzle #135 requires **GPU D1 kangaroo** on [0, R1²) — small-span Wrapped CT cannot
cover D1 at this tier.

**Solver:** `python3 solve_puzzle135.py --tier focus --workers 32`

| Export | Status |
|--------|--------|
| `export_ctheory_gpu_d1.py` | **Use for #135** |
| `export_ctheory_wrapped.py` | Lower-tier puzzles |
| `export_ctheory_phase3.py` | Deprecated |

---

## Budget math (4× A100 bare metal, focus tier ~16 slots)

| Plan | Workers | Slots | Est. wall | Cost |
|------|---------|-------|-----------|------|
| **Focus GPU D1** | 4× GPU | 48 slots | ~2–8 hr | **~$30–80** |
| Focus CPU | 32–64 CPU | 48 | days | smoke only |

**$250 is plenty** for multiple focus + quick Wrapped CT attempts.

---

## Step 1 — Deploy Vultr bare metal

| Plan | Best for |
|------|----------|
| **vbm-48c-1024gb-4-a100-gpu** (4× A100) | **Recommended** — 48+ CPU cores for parallel wrapped hunt |
| vbm-64c-2048gb-8-l40-gpu | More CPU workers |
| 32 vCPU cloud | `userdata-32cpu.yaml` — CPU only, cheaper |

---

## Step 2 — One-shot bootstrap (Wrapped CT)

```bash
ssh root@YOUR_VULTR_IP
curl -sL https://raw.githubusercontent.com/escache/distinguished-kangaroo/cursor/ctheory-speedup-0faf/vultr/bootstrap.sh | bash
```

Or manually:

```bash
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
git checkout cursor/ctheory-speedup-0faf
pip3 install coincurve
python3 export_ctheory_wrapped.py --tier focus
bash vultr/run_wrapped_all.sh $(nproc)
```

Environment variables:

| Var | Default | Meaning |
|-----|---------|---------|
| `TIER` | `focus` | Export tier: focus, quick, normal, wide |
| `NUM_WORKERS` | `nproc` | Parallel CPU workers |

---

## Step 3 — Monitor

```bash
tail -f output/vultr_wrapped/w0.log
cat output/SOLVED.txt
python3 vultr/verify_solution.py output/SOLVED.txt
```

---

## Step 4 — Widen search if miss

```bash
python3 export_ctheory_wrapped.py --tier quick
bash vultr/run_wrapped_all.sh $(nproc)
```

---

## Local test before deploy

```bash
pip install coincurve
python3 analyze_ctheory_puzzle135.py --self-test
python3 export_ctheory_wrapped.py --tier focus
python3 vultr/run_wrapped_slot.py --slot-id 0 --max-steps 50000  # smoke
```

---

## Legacy RCKangaroo (deprecated)

`vultr/setup_rckangaroo.sh` + `run_phase3_batch.sh` used raw D1 configs (~2^90 width).
Do not use for C-Theory #135. Kept for reference only.

Future work: CUDA port of `wrapped_ct_kangaroo` for true GPU acceleration.
