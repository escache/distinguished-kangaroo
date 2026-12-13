# C-Theory CUDA modules

Each directory is one **module** that will eventually replace or accelerate the
matching Rust/Python capability. Build order:

1. **BASE** — `rust/kangaroo_fast` (required; ~40–50× Python herd stepping)
2. **herd_step/** — CUDA port of `KangarooHerd::step` (Montgomery batch-add)
3. **d1_search/** — D1 interval kangaroo using `herd_step`
4. **pwsk_budget/** — optional device-side budget / strata helpers

Shared field arithmetic: reuse `cuda/secp256k1_gpu.cuh`.

Mark a module ready by writing an empty `.ready` file after the kernel ships,
or set `CTHEORY_CUDA_<MODULE>=1`.
