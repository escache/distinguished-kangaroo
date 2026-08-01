# GPU anchor hunt — quickstart (~minutes on RTX 4090)

This Cursor Cloud agent **has no GPU**. Run the hunt on any NVIDIA CUDA machine.

## Fastest path (anchor ±40b, ~2^21 ops)

The hunt itself is seconds of GPU work — build and boot time dominate.

| Provider | Plan | Est. cost | Est. time |
|----------|------|-----------|-----------|
| **RunPod** | RTX 5090 pod | ~$1/hr | 2–10 min |
| **RunPod** | RTX 4090 pod | ~$0.40/hr → **&lt;$0.20** | 2–10 min |
| **Lambda** | 1× A10/4090 | ~$0.60/hr | 2–10 min |
| **Vultr** | no 4090/5090 in catalog — 8× A100 bare metal only | $11.92/hr preemptible | 2–10 min |

Prefer a 4090/5090: RCKangaroo v4's turbo kernels only exist for compute cap 8.9
and 12.0, so an A100 runs the slower generic kernel at several times the price.

---

## Option A — Vultr API (automated)

```bash
export VULTR_API_KEY="from https://my.vultr.com/settings/#settingsapi"
bash vultr/deploy_gpu_anchor_api.sh --list-only   # GPU plans + SSH keys
bash vultr/deploy_gpu_anchor_api.sh               # deploy + hunt on boot
```

See [`VULTR_API_DEPLOY.md`](VULTR_API_DEPLOY.md) for manual `curl` / SSH key API.

## Option A2 — Vultr console user-data (manual)

1. [Vultr](https://www.vultr.com/) → **Deploy** → **Bare Metal** or **Cloud GPU**
2. Image: **Ubuntu 22.04** with NVIDIA drivers (or CUDA template)
3. **User Data** → paste entire file: `vultr/userdata-gpu-anchor.yaml`
4. Edit `chpasswd` password and/or `ssh_authorized_keys` **before** deploy
5. Deploy → wait 5–10 min → check:

```bash
ssh root@YOUR_IP
tail -f /var/log/ctheory/bootstrap.log
cat /var/log/ctheory/SOLVED.txt   # on hit
```

---

## Option B — Manual SSH (any GPU box)

```bash
ssh root@YOUR_GPU_IP
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
pip3 install coincurve

# One command: build RCKangaroo + run anchor hunt + recover k135
bash vultr/run_anchor_hunt.sh

# Faster solver (PSCKangaroo, a fork of RCKangaroo with concurrent mode,
# -ramlimit, compact DPs, and crash-safe checkpoints):
#   SOLVER=psckangaroo bash vultr/run_anchor_hunt.sh
#
# Unified CLI (list/run/batch/status/recover):
#   python3 vultr/gpu_solve.py run output/forward/reduction_windows/block1/001_A_z_spm58b.txt \
#     --solver psckangaroo --ramlimit 8
#
# One-shot any-config runner (sets up Python venv + builds solver + runs):
#   SOLVER=psckangaroo RAMLIMIT=8 bash vultr/one_shot_gpu.sh \
#     output/forward/reduction_windows/block1/001_A_z_spm58b.txt
```

Your exact rckangaroo command (generated automatically):

```bash
rckangaroo -dp 14 -range 40 -start 269a25ef14b957ba61e2835 \
  -pubkey 0359b128616d4ecd0eccfdc5c6c7d2487bdf1b0e33b689d66a4a3e744e2075cf24 \
  -gpu 0
```

On hit, recover (RCKangaroo returns **D1**, not k135):

```bash
python3 scripts/recover_k135_from_d1.py -f vendor/RCKangaroo/RESULTS.TXT
python3 vultr/verify_solution.py output/SOLVED.txt
```

---

## Option C — RunPod (automated, recommended)

Only RunPod/Lambda sell the cards with RCKangaroo turbo kernels.

```bash
export RUNPOD_API_KEY="from https://console.runpod.io/user/settings"
bash runpod/deploy_gpu_bench.sh --list-only   # GPU types + $/hr, no spend
bash runpod/deploy_gpu_bench.sh               # 5090 → benchmark → auto-destroy
HUNT=1 bash runpod/deploy_gpu_bench.sh        # also run the anchor hunt
```

The pod is destroyed on every exit path unless `KEEP=1`. Manual route: create a
pod with a CUDA **devel** image (needs `nvcc`), then run **Option B** above.

---

## If anchor misses

```bash
# Wider window (~2^25 ops, still minutes on 4090)
ANCHOR_BITS=48 bash vultr/run_anchor_hunt.sh

# Full D1 slot (~2^47 ops, ~3 h on one 4090, ~$2)
python3 export_ctheory_gpu_d1.py --tier minimal
bash vultr/run_gpu_d1_batch.sh
```

See `vultr/GPU_PLAYBOOK.md` for focus-tier multi-slot runs.

---

## Verify environment before hunt

```bash
nvidia-smi                    # must show GPU
nvcc --version                # CUDA toolkit (for RCKangaroo build)
cmake --version               # RCKangaroo v4 builds with CMake, not make
bash vultr/benchmark_gpu.sh   # measured GKeys/s + #135 ETAs for this box
python3 -m agentflow ...      # optional: pip install -e ".[dev]" in repo
python3 analyze_ctheory_puzzle135.py --self-test
```
