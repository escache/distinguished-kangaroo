# GPU deployment

Everything needed to take an exported search manifest and run it on rented GPUs:
building the third-party solvers, provisioning pods, sharding slots, watching
logs, and recovering a key from a hit.

## Which solver

| Solver | Notes |
| --- | --- |
| **RCKangaroo** (`RetiredC/RCKangaroo`) | Default. v4 ships turbo assembly kernels only for compute capability 8.9 (RTX 4090) and 12.0 (RTX 5090); everything else falls back to a generic CUDA path. Built by `vultr/setup_rckangaroo.sh` / `scripts/setup_rckangaroo_local.sh`. |
| **PSCKangaroo** | Faster fork with concurrent mode and RAM-safe checkpoints. `SOLVER=psckangaroo` selects it; built by `vultr/setup_psckangaroo.sh`. |

Both are driven through `vultr/rckangaroo_cmd.py` and `vultr/gpu_solve.py`.

## Phase-3 mode selection

| Mode | When | Ops per slot | Export |
| --- | --- | --- | --- |
| `d1_kangaroo` | N≥130, i.e. #135 | ~2^47 | `export_ctheory_gpu_d1.py` |
| `wrapped_ct` | N<130 | ~2^25 | `export_ctheory_wrapped.py` |

`export_ctheory_phase3.py` is deprecated. Wrapped CT cannot cover D1 at #135
because the wrap span is negligible next to `R1²`.

## The cost model

`kangaroo_solver/gpu_cost.py` on `main`:

```python
GPU_THROUGHPUT_PROFILES = {"RTX 4090": 8.0e9, "RTX 3090": 4.0e9}
GPU_PROFILE_SOURCE = "RetiredC/RCKangaroo README"
PLAYBOOK_COMPLETION_FACTOR = 2.5
```

Three properties are worth noting. The throughput numbers come from a README, not
a measurement. The 2.5× completion factor is a deliberate pessimism knob, so the
minimal tier reads "~1.3 h raw / ~3.4 h conservative". And `estimate_batch()`
takes `hourly_rate=None` by default rather than inventing a price — because the
GPU it models is not rentable from the provider the scripts target.

**Vultr sells no RTX 4090 or 5090.** `vultr/GPU_PLAYBOOK.md` says so explicitly:
the 8 GKeys/s figure is for hardware that must come from RunPod, Vast or Lambda.
`VULTR_GPU_PLANS` lists A16/A40-class plans that are much slower per dollar for
this workload.

[`devin/1785329195-gpu-benchmark`](Branch-devin-1785329195-gpu-benchmark.md)
(PR [#71](https://github.com/escache/distinguished-kangaroo/pull/71)) replaces the
guesses with measurements and finds them wrong in both directions — see
[Evidence and claims](Evidence-and-Claims.md#claim-4--the-gpu-cost-model-was-measured-not-guessed).

## RunPod

The working path today. `runpod/deploy_p135_max_gpu.sh` shards focus-tier D1 slots
across pods over the REST API plus SSH; `runpod/worker_bootstrap.sh` runs on each
pod to clone the repo and process its slot range.

```bash
export RUNPOD_API_KEY=rpa_...
bash runpod/deploy_p135_max_gpu.sh --add 8    # create 8 pods and start work
bash runpod/deploy_p135_max_gpu.sh            # reuse existing pods
bash runpod/deploy_p135_max_gpu.sh --status   # tail worker logs
```

Two open branches add more RunPod deployers:
[profanity offset grinding](Branch-cursor-profanity-offset-grind-8a23.md) and
[multi-GPU vanity search](Branch-cursor-cuda-vanity-multi-gpu-5058.md).

## Vultr

| Asset | Purpose |
| --- | --- |
| `GPU_PLAYBOOK.md` | The main #135 runbook: mode selection, budget math, provider caveats |
| `GPU_ANCHOR_QUICKSTART.md` | Fast anchor ±40b hunt on 4090-class hardware |
| `VULTR_API_DEPLOY.md`, `USERDATA_README.md` | API and cloud-init documentation |
| `setup_rckangaroo.sh`, `setup_psckangaroo.sh` | Build the solvers |
| `run_gpu_d1_batch.sh` | Primary batch runner over exported D1 configs |
| `run_anchor_hunt.sh`, `one_shot_gpu.sh`, `run_all_gpus.sh` | Single-shot and all-GPU runners |
| `run_wrapped_{slot,batch,all}.sh`, `run_phase3_batch.sh` | Lower-tier and legacy paths |
| `gpu_solve.py`, `rckangaroo_cmd.py`, `verify_solution.py` | Python wrappers and verification |
| `userdata-gpu-anchor.yaml`, `userdata-32cpu.{sh,yaml}` | Cloud-init for GPU and 32-CPU boxes |
| `bootstrap.sh`, `deploy_gpu_anchor_api.sh` | Instance bootstrap and API deploy |
| `requirements-gpu.txt` | GPU-side Python dependencies |

## End-to-end

```bash
# 1. Export slots on any machine
python3 export_ctheory_gpu_d1.py --tier focus
#    → output/ctheory_gpu_d1/*.txt plus manifest.json

# 2a. Rent and run on RunPod
export RUNPOD_API_KEY=rpa_...
bash runpod/deploy_p135_max_gpu.sh --add 4

# 2b. Or run on a box you already have
bash scripts/setup_rckangaroo_local.sh
bash vultr/run_gpu_d1_batch.sh

# 3. Turn a hit into a key
python3 scripts/recover_k135_from_d1.py <hit-file>
python3 vultr/verify_solution.py
```

A solver config is three lines — range minimum in hex, range maximum in hex, and
the compressed public key — which is why the same configs work with RCKangaroo,
PSCKangaroo and JeanLucPons/Kangaroo.

## The portable bundle

`packages/cloud-gpu-solver/` is a self-contained copy (vendored `kangaroo_solver`,
`gpu_solve` launcher, setup scripts, `requirements-gpu.txt`) for dropping onto a
rented box without cloning the whole monorepo.

```bash
bash packages/build_cloud_gpu_package.sh      # rebuild from the monorepo
# on the GPU box:
SOLVER=psckangaroo RAMLIMIT=8 bash one_shot_gpu.sh /path/to/config.txt
./gpu_solve run /path/to/config.txt --solver psckangaroo --ramlimit 8
```

## Known deployment traps

Collected from the fixes on
[`devin/1785329195-gpu-benchmark`](Branch-devin-1785329195-gpu-benchmark.md) and
`cursor/p135-max-gpu-hunt-7f0b` (merged):

* **Stale `RESULTS.TXT`.** RCKangaroo appends to a results file; if it is not
  removed before and after each run, the next slot reports the previous slot's hit
  as its own. This produced false-positive D1 hits.
* **`make` no longer exists upstream.** RCKangaroo v4 builds with CMake, and needs
  `-DCMAKE_CUDA_ARCHITECTURES=<detected capability>` — the upstream gencode list
  covers only 61/75/86/89, so A100 and H100 silently ran JIT-compiled sm_75 PTX.
* **Shell functions that both echo and return.** `ensure_ssh_key` printed
  "Reusing SSH key id=…" to stdout *and* returned the id, so `$(ensure_ssh_key)`
  captured both lines into the API payload. Informational output belongs on stderr.
* **`nvidia/cuda` devel images have no sshd**, so the RunPod deployer bootstraps
  one in `dockerStartCmd`.
* **Vultr GPU plans may be refused outright** on a given account
  (`"Please open a support request for access to this product"`, or a monthly fee
  cap), which is what pushed the workflow to RunPod.
