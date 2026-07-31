# `cursor/profanity-offset-grind-8a23` — Profanity offset grinding on CUDA

| | |
| --- | --- |
| Pull request | [#81 — Profanity offset grinding on CUDA + RunPod deploy for 1Prestige](https://github.com/escache/distinguished-kangaroo/pull/81) (draft) |
| Commits ahead of merge base | 5 |
| Behind `main` | 0 |
| Files changed | 11 (+716 / −54) |
| Last commit | 2026-07-30, Cursor Agent |

Extends the Profanity scanner to cover the hypothesis the exhaustive sweep left
open.

## Why

The offset-0 sweep over the full 2^32 MT19937-64 seed space already returned zero
hits against the funded-address index. That rules out "the key *is* the seed
expansion" but not "the key is a small offset from it" — which is exactly how
Profanity grinds toward a prefix: it starts from a base key and adds `1` to the
scalar repeatedly.

## What it adds

* **`profanity_cuda --offset-window N`** — checks offsets `0..N` per seed. After
  one scalar multiplication it advances by incremental `+G` point addition, so
  throughput stays near the ~100M keys/s offset-0 rate on RTX 5090-class hardware
  instead of collapsing by a factor of `N`.
* **Verbose closest-match tracking** — reports the best partial match every 4096
  seeds, so a long sweep produces evidence of progress rather than silence.
* **`scripts/build_target_index.py`** — builds a single-address hash160 index for
  targeted scans, instead of loading the full funded-address index.
* **`runpod/deploy_profanity_offset.sh`** — shards the 2^32 seed space across
  pods, each running both word orders sequentially.
* **`runpod/profanity_worker_bootstrap.sh`** — remote worker: build the CUDA
  binary, build the target index, run the sweep.

A base58 decode bug in the verbose path was fixed along the way, and the three
sibling `.cu` files (`lowkey_cuda.cu`, `milksad_cuda.cu`, `milksad_bip39_cuda.cu`)
each take a one-line change from the shared `secp256k1_cuda.cuh` update.

## Running it

```bash
python3 scripts/build_target_index.py 1Prestige1zSYorBdz94KA2UbJW3hYLTn4 -o prestige.h160
nvcc -O3 -arch=sm_120 -o profanity_cuda rust/profanity_scan/cuda/profanity_cuda.cu
./profanity_cuda --index prestige.h160 --offset-window 65535 \
    --word-order high --out hits_high.jsonl

export RUNPOD_API_KEY=rpa_...
bash runpod/deploy_profanity_offset.sh --add 4
bash runpod/deploy_profanity_offset.sh --status
```

## Cost

A full `2^32 × 65536` sweep is about **30 GPU-days** on one RTX 5090 at ~100M
keys/s. Sharding across pods trades money for wall time linearly.

## Status of the search

The PR's own test plan marks the CUDA compile and `--verify` on a real GPU pod as
**not yet done**; only the two Python-side tests
(`tests/test_profanity_scan.py`, `tests/test_build_target_index.py`) have run. No
hits are claimed.

## Landing considerations

* `output/profanity_cuda_sweep.md` is updated in place, so the sweep report and
  the code land together.
* The target is a specific third-party address. Anything recovered would need the
  responsible-disclosure judgement described in
  [Weak-entropy research](Weak-Entropy-Research.md#ethics), not just a commit.
* No conflicts: zero commits behind `main`.

## Related

* [Weak-entropy research](Weak-Entropy-Research.md)
* [GPU deployment](GPU-Deployment.md)
* [`devin/1785134025-profanity-vuln`](Branch-devin-1785134025-profanity-vuln.md) — the other open Profanity hypothesis
