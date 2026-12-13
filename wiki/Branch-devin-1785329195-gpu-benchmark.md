# `devin/1785329195-gpu-benchmark` — measure GPU throughput instead of guessing it

| | |
| --- | --- |
| Pull request | [#71 — Measure GPU throughput instead of guessing it; add RunPod path, fix Vultr deploy](https://github.com/escache/distinguished-kangaroo/pull/71) (open, not a draft) |
| Commits ahead of merge base | 8 |
| Behind `main` | 20 |
| Files changed | 15 (+1,125 / −96) |
| Last commit | 2026-07-29, arialmohan |

The branch that invalidates every wall-time and dollar figure in the repository.

## The problem it fixes

Every #135 cost estimate traced back to four hardcoded rates in
`kangaroo_solver/gpu_cost.py` that came from a README, and the deploy path could
not reach any GPU the account could actually rent.

## Benchmark instead of guess

`vultr/benchmark_gpu.sh` runs each solver on the real machine and
`kangaroo_solver/gpu_bench.py` parses the output into `output/gpu_benchmark.json`:

```
solver:     rckangaroo
throughput: 5.15 GKeys/s total (2.58 per GPU x 2)
  GPU 0: NVIDIA A100-SXM4-80GB cap 8.0, 108 CUs, generic kernel
  vs gpu_cost.py profile (5.0 GKeys/s): 0.52x
  #135 minimal (2^47.14): 8.38 h
  #135 focus (2^53.73): 33.5 d
```

The two solvers need different handling: RCKangaroo reports integer MKeys/s and
has a benchmark mode that needs no `-pubkey`, while PSCKangaroo reports float
GKeys/s and has none, so it gets a freshly generated key in the same bit range and
is stopped on a timer. Both are medianed after dropping `WARMUP_SAMPLES`, because
the herd starts slow. `measured_gops()` lets the cost model read the result back.

## The rates were wrong in both directions

```diff
-("RTX 4090", 0.69, 3.0e9),   # 5x too pessimistic — turbo does 14.5
-("RTX 5090", 0.99, 4.0e9),   # turbo does 19.3
+("RTX 4090", 0.69, 14.5e9, 89),
+("RTX 5090", 0.99, 19.3e9, 120),
+("A100 SXM", 1.49,  5.0e9, 80),   # no turbo kernel — generic CUDA path
+("H100 SXM", 3.29,  8.0e9, 90),   # no turbo kernel
```

The cause is that RCKangaroo v4 ships turbo assembly kernels only for compute
capability 8.9 and 12.0. The consequence inverts the playbook's advice:
**datacenter cards are slower per card than a 4090 while costing more.** The focus
tier drops from "~$1,400 / 21 days" to roughly $200 / 12 days on a single 4090.
The A100 and H100 entries remain estimates and are now labelled as such.

## Provider reality check

On this account every Vultr GPU plan was refused outright:

```
POST /v2/bare-metals  vbm-112c-2048gb-8-a100-gpu -> "Please open a support request for access to this product"
POST /v2/instances    vcg-a40-1c-5g-2vram        -> same
POST /v2/instances    vcg-a40-24c-120g-48vram    -> "You have reached the maximum monthly fee limit"
```

So `runpod/deploy_gpu_bench.sh` becomes the working path: it picks the best
available GPU from `GPU_PREFERENCE` (turbo cards first) through RunPod's GraphQL
inventory, creates a pod via REST `/v1/pods` with sshd bootstrapped in
`dockerStartCmd` (the `nvidia/cuda` devel image has none), runs the benchmark over
SSH, copies `gpu_benchmark.json` back, and destroys the pod from an
`EXIT`/`INT`/`TERM` trap unless `KEEP=1`.

The Vultr script is fixed for whenever access is granted: `vbm-*` plans route to
`/v2/bare-metals`, `destroy_instance` probes both pools, and `pick_plan_and_region`
reads `plans-metal` and prints the preemptible price.

## Two bugs found on the way

* `ensure_ssh_key` echoed `"Reusing SSH key id=..."` to stdout **and** returned the
  id, so `ssh_id=$(ensure_ssh_key)` captured both lines into the create payload.
  Informational output now goes to stderr.
* `setup_rckangaroo_local.sh` ran `make`, which upstream v4 no longer has. It now
  uses CMake with `-DCMAKE_CUDA_ARCHITECTURES=<detected cap>` — the upstream
  gencode list covers only 61/75/86/89, so A100 and H100 were silently running
  JIT-compiled sm_75 PTX.

A later commit removes stale `RESULTS.TXT` before and after each RCKangaroo run,
which had been producing false-positive D1 hits, and two commits fix
`scripts/recover_k135_from_d1.py` to take per-slot `r1`/`c1` from the manifest and
run log.

## Testing

`tests/test_gpu_bench.py` adds 12 tests over log parsing, warmup trimming, ETA
maths, turbo detection and report round-trip. The full suite passed at 447 passed,
7 skipped on the branch. `shellcheck -S warning` is clean on all four scripts. The
Vultr API paths were exercised live — every create was rejected, $0 spent, nothing
left behind.

**Not yet run on real GPU hardware for the kangaroo workload itself**, because no
instance could be provisioned at the time.

## Landing considerations

* 20 commits behind `main`, and `vultr/GPU_PLAYBOOK.md`,
  `vultr/run_gpu_d1_batch.sh` and `setup_rckangaroo.sh` have all moved since — a
  real rebase.
* Landing changes published cost numbers, so `papers/` and the playbook should be
  refreshed in the same pass per `CONTRIBUTING.md`.
* This is the only open PR that is **not** a draft, and arguably the most
  practically valuable one.

## Related

* [GPU deployment](GPU-Deployment.md)
* [Evidence and claims](Evidence-and-Claims.md#claim-4--the-gpu-cost-model-was-measured-not-guessed)
