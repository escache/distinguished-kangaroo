# `cursor/cuda-vanity-multi-gpu-5058` — multi-GPU CUDA vanity generators

| | |
| --- | --- |
| Pull request | [#82 — Add multi-GPU CUDA Ethereum vanity address generator](https://github.com/escache/distinguished-kangaroo/pull/82) (draft) |
| Commits ahead of merge base | 4 |
| Behind `main` | 0 |
| Files changed | 14 (+1,690 / −0) |
| Last commit | 2026-07-30, Cursor Agent |

The newest branch. Two CUDA vanity-address generators — Ethereum first, then
Bitcoin legacy P2PKH — with deployment automation for RunPod and Vultr.

Despite the PR title, both chains are covered: `vanity_evm_cuda.cu` came first and
`vanity_btc_cuda.cu` followed in a later commit.

## Files

| Path | Role |
| --- | --- |
| `cuda/vanity/vanity_evm_cuda.cu` | Ethereum vanity search (428 lines) |
| `cuda/vanity/vanity_btc_cuda.cu` | Bitcoin legacy P2PKH vanity search (471 lines) |
| `cuda/vanity/keccak256.cuh` | Keccak-256 device implementation for EVM addresses |
| `cuda/vanity/base58.cuh` | Base58 encoding on device for `1...` prefixes |
| `cuda/vanity/vanity_{btc,evm}_host_test.cpp` | Host-side self-tests that need no GPU |
| `cuda/vanity/Makefile`, `README.md` | Build with auto-detected CUDA architecture |
| `runpod/deploy_vanity_btc.sh` | Pod creation, prefix distribution, status, teardown |
| `runpod/vanity_bootstrap.sh` | Per-pod build and run |
| `vultr/userdata-vanity-btc.yaml` | Cloud-init for a Vultr GPU instance |
| `tests/test_vanity_btc.py`, `tests/test_vanity_evm.py` | Thin pytest wrappers around the host self-tests |

## Running it

```bash
# Local, on any CUDA host
make -C cuda/vanity
./cuda/vanity/vanity-btc --prefix 1Love --devices all

# RunPod
export RUNPOD_API_KEY=rpa_...
export VANITY_PREFIX=1YourPattern
bash runpod/deploy_vanity_btc.sh --add 1
bash runpod/deploy_vanity_btc.sh --status
bash runpod/deploy_vanity_btc.sh --destroy

# Vultr: paste vultr/userdata-vanity-btc.yaml as User Data, editing VANITY_PREFIX

# No GPU required
make -C cuda/vanity self-test-host-btc
python3 -m pytest tests/test_vanity_btc.py -q
```

Each pod runs with `--blocks 2048 --iters 1024`, roughly 268M keys per launch per
GPU.

## Where it fits

Vanity generation is the *inverse* of the
[weak-entropy workstream](Weak-Entropy-Research.md): Profanity was a vanity
generator whose weak seeding made its outputs recoverable, and this branch builds
a vanity generator of the same shape. The shared machinery — device secp256k1,
hash160, base58, multi-GPU sharding, RunPod orchestration — is the same code that
`rust/profanity_scan/cuda/` uses to *attack* those addresses.

The final commit, "Fix CUDA base58 device compile and RunPod nvcc PATH", is a
reminder that the `nvidia/cuda` images need explicit `PATH` handling — the same
class of problem catalogued under
[GPU deployment traps](GPU-Deployment.md#known-deployment-traps).

## Landing considerations

* The host self-tests are the whole verification story; nothing has been run on a
  real GPU in CI, and CI does not run pytest anyway.
* `cuda/vanity/.gitignore` keeps built binaries out of the tree.
* No conflicts: zero commits behind `main`.

## Related

* [GPU deployment](GPU-Deployment.md)
* [Weak-entropy research](Weak-Entropy-Research.md)
* [`cursor/profanity-offset-grind-8a23`](Branch-cursor-profanity-offset-grind-8a23.md)
