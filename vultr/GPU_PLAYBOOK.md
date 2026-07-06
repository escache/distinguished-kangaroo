# Vultr — Puzzle #135 C-Theory Run ($250 budget)

## Important: use Wrapped CT export (not legacy D1)

| Export | Algorithm | Ops/slot | Status |
|--------|-----------|----------|--------|
| **`export_ctheory_wrapped.py`** | Wrapped CT multi-target | **~2^25** | **Use this** |
| `export_ctheory_phase3.py` | Raw D1 RCKangaroo | ~2^45 | **Deprecated — wrong** |

Wrapped CT cannot be expressed as a single RCKangaroo interval kangaroo. The Vultr
runner parallelizes Python `wrapped_ct_kangaroo` (coincurve) across all CPU cores on
the bare-metal box. GPUs are optional for future CUDA port.

---

## Budget math (4× A100 bare metal, focus tier ~16 slots)

| Plan | Workers | Slots | Est. wall | Cost |
|------|---------|-------|-----------|------|
| **Focus burst** | 32–64 CPU | 16 | ~30–90 min | **~$15–40** |
| Quick tier | 64 CPU | ~48 slots | hours | ~$50–100 |
| Legacy RCKangaroo D1 | 4 GPU | 50 | ~100 GPU·hr | **Don't** |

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
