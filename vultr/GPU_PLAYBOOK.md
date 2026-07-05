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

## Step 1 — Create Vultr GPU instance

1. [Vultr Console](https://my.vultr.com/) → **Deploy** → **Cloud GPU**
2. Pick **NVIDIA RTX 4090** (cheapest viable for kangaroo)
3. Region: any with 4090 availability (US/EU)
4. OS: **Ubuntu 22.04** with CUDA drivers (or Ubuntu + install CUDA)
5. Size: **1 GPU** first to test build (~$0.78/hr), then scale to **4 GPU** instances OR 1× multi-GPU if offered
6. Add SSH key, deploy

> **Tip:** Spin up **4 separate 1×4090 instances** and split configs 0–12, 13–25, 26–37, 38–49 — easier than multi-GPU cluster setup.

---

## Step 2 — Upload project files

From your laptop (or this repo):

```bash
# Pack Phase-3 configs + scripts
cd distinguished-kangaroo
tar czf vultr_ctheory135.tgz \
  vultr/ \
  output/ctheory_phase3/ \
  output/puzzle135_kangaroo.txt \
  kangaroo_solver/puzzle_db.py \
  data/puzzle_targets.csv

scp vultr_ctheory135.tgz root@YOUR_VULTR_IP:/root/
```

Or clone repo on the instance:

```bash
ssh root@YOUR_VULTR_IP
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
git checkout cursor/ctheory-speedup-0faf
```

---

## Step 3 — Build RCKangaroo (on GPU instance)

```bash
ssh root@YOUR_VULTR_IP
bash vultr/setup_rckangaroo.sh
```

This installs CUDA deps, clones [RCKangaroo](https://github.com/RetiredC/RCKangaroo), and builds.

---

## Step 4 — Run Phase-3 batch (C-Theory fast path)

**Single GPU — top priority configs:**

```bash
cd /root/distinguished-kangaroo   # or extracted tgz
bash vultr/run_phase3_batch.sh 0 12    # configs 0-12 (TRAILING + FUSED center)
```

**4 GPUs — split work:**

| Instance | Command |
|----------|---------|
| GPU-1 | `bash vultr/run_phase3_batch.sh 0 12` |
| GPU-2 | `bash vultr/run_phase3_batch.sh 13 25` |
| GPU-3 | `bash vultr/run_phase3_batch.sh 26 37` |
| GPU-4 | `bash vultr/run_phase3_batch.sh 38 49` |

Monitor:

```bash
tail -f output/vultr_phase3.log
```

On hit → `output/SOLVED.txt` with private key.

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
