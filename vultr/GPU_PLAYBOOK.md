# Vultr GPU — Puzzle #135 C-Theory Run ($250 budget)

## Budget math (RTX 4090 ~$0.78/GPU/hr on Vultr)

| Plan | GPUs | Hours | Cost | What you get |
|------|------|-------|------|--------------|
| **Recommended** | 4× 4090 | 2 hr | **~$6** | Top 50 Phase-3 configs in parallel |
| Aggressive | 8× 4090 | 4 hr | **~$25** | Full top-50 + retries / wider window |
| Max burst | 8× 4090 | 24 hr | **~$150** | Multiple full sweeps + classical fallback |
| Classical (don't) | 1× 4090 | 300 hr | **~$234** | Full-range 2^67.5 — still not enough |

**$250 is plenty** for several C-Theory attempts. Spend **~$10–30** on the first serious run.

---

## Step 1 — Create Vultr GPU instance (your Deploy Beta UI)

From your screenshot you have **Bare Metal** with NVIDIA options:

| Plan | GPUs | Best for |
|------|------|----------|
| **vbm-48c-1024gb-4-a100-gpu** | **4× A100** | **Recommended** — one box, run all 50 configs in parallel |
| vbm-64c-2048gb-8-l40-gpu | 8× L40S | Faster but pricier |
| vbm-72c-480gb-gh200-gpu | 1× GH200 | Cheapest single-GPU test |

**Recommended:** deploy **one** `4× A100 PCIe` bare metal in **Los Angeles** (or nearest).

1. [Deploy Beta](https://console.vultr.com/deploy-beta/) → **Bare Metal** → filter **NVIDIA**
2. Select **vbm-48c-1024gb-4-a100-gpu** (4× A100)
3. Image: **Ubuntu 22.04** + NVIDIA drivers
4. Add your **SSH key**
5. Deploy

> One 4×GPU box beats 4 separate instances — use `bash vultr/run_all_gpus.sh 4`.

**Budget:** 4× A100 bare metal varies; if ~$3–8/GPU/hr, a **2-hour run ≈ $24–64**. Still well under $250.

---

## Step 2 — SSH in and one-shot bootstrap

```bash
ssh root@YOUR_VULTR_IP
curl -sL https://raw.githubusercontent.com/escache/distinguished-kangaroo/cursor/ctheory-speedup-0faf/vultr/bootstrap.sh | bash
```

Or manually:

```bash
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
git checkout cursor/ctheory-speedup-0faf
bash vultr/bootstrap.sh
```

This will: install deps → build RCKangaroo → detect GPU count → run all 50 Phase-3 configs.

---

## Step 3 — Build RCKangaroo (on GPU instance)

```bash
ssh root@YOUR_VULTR_IP
bash vultr/setup_rckangaroo.sh
```

This installs CUDA deps, clones [RCKangaroo](https://github.com/RetiredC/RCKangaroo), and builds.

---

## Step 4 — Monitor

```bash
# Multi-GPU logs
tail -f output/vultr_workers/gpu0.log

# RCKangaroo writes here on solve
cat RESULTS.TXT
python3 vultr/verify_solution.py output/SOLVED.txt
```

RCKangaroo CLI (per config):

```bash
python3 vultr/rckangaroo_cmd.py output/ctheory_phase3/puzzle135_ctheory_p3_0000_r232003_c0.txt --gpu 0
# → rckangaroo -dp 22 -range 90 -start 0 -pubkey 0318a3ff... -gpu 0
```

---

## Step 5 — Verify & spend safely

```bash
# Verify key matches puzzle #135 pubkey
python3 vultr/verify_solution.py output/SOLVED.txt

# Check balance on-chain before celebrating
# ~13.5 BTC at 16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v
```

**When spending:** use private relay (MARA Slipstream, Ocean, own node) — **never** public mempool first.

---

## Step 6 — Destroy instances

**Destroy all GPU instances when done** — hourly billing continues until deleted.

```bash
# Vultr console → Instances → Destroy
```

---

## Fallback — classical full-range (one 4090, long run)

Only if C-Theory Phase-3 all miss and you want a lottery ticket:

```bash
./rckangaroo -gpu \
  -range 0x4000000000000000000000000000000000 \
          0x7fffffffffffffffffffffffffffffffff \
  -pub 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

At ~$0.78/hr this burns **~$234** in 300 hours and still probably won't finish. **Not recommended** with $250.

---

## Files in this pack

| File | Purpose |
|------|---------|
| `setup_rckangaroo.sh` | Build RCKangaroo + CUDA on Ubuntu |
| `run_phase3_batch.sh` | Run manifest configs `START`–`END` on one GPU |
| `verify_solution.py` | Check k·G == puzzle #135 pubkey |
| `../output/ctheory_phase3/` | 50 pre-built kangaroo configs |

---

## Expected timeline (4× 4090)

| Phase | Time |
|-------|------|
| Instance setup + build | 30–60 min (one-time) |
| Phase-3 batch (50 configs) | **30–90 min** |
| **Total first attempt** | **~2 hours, ~$6** |

If miss → export wider R2 window (`python3 export_ctheory_phase3.py --r2-pct 0.05 --max-configs 100`) and rerun (~$10 more).
