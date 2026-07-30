# CUDA vanity address generator (multi-GPU)

High-throughput Ethereum vanity address search using NVIDIA CUDA. Reuses the
secp256k1 field arithmetic from `cuda/secp256k1_gpu.cuh` and adds Keccak-256
for EVM address derivation.

## How it works

Same cryptographic pipeline as [privatekeyfinder.io](https://privatekeyfinder.io/vanity-generator),
but on the GPU instead of WASM:

1. **Random private key** → secp256k1 scalar multiply (`k * G`)
2. **Keccak-256** of uncompressed public key `(x || y)` → last 20 bytes = address
3. **Pattern match** on prefix/suffix (case-insensitive hex)
4. **Incremental EC**: after the first `k*G`, each next key is `P += G` (one point
   add instead of a full scalar multiply — the same trick profanity/VanitySearch use)

Multi-GPU: one host thread per GPU, each with a disjoint key subspace via
`(gpu_id, thread_id, counter)` seeding and strided counters.

## Build

Requires CUDA toolkit (`nvcc`) and an NVIDIA GPU.

```bash
make -C cuda/vanity
```

Override GPU arch if needed:

```bash
make -C cuda/vanity CUDA_ARCH=sm_89   # RTX 4090
make -C cuda/vanity CUDA_ARCH=sm_90   # H100
```

CPU-only self-test (no GPU required — exercises host-side keccak + secp256k1):

```bash
make -C cuda/vanity self-test-host
```

## Usage

```bash
# Single GPU
./cuda/vanity/vanity-evm --prefix dead

# Prefix + suffix
./cuda/vanity/vanity-evm --prefix cafe --suffix beef

# Multi-GPU (all devices)
./cuda/vanity/vanity-evm --prefix 1234 --devices all

# Specific GPUs
./cuda/vanity/vanity-evm --prefix abcd --devices 0,1,2,3
```

Output is JSON with address, private key, timing, and throughput.

## Expected performance

| Hardware | Approx. throughput (EVM) |
|----------|--------------------------|
| Browser WASM (8 threads) | ~0.05–0.2 M keys/s |
| RTX 3090 (1 GPU) | ~500–1,500 M keys/s |
| RTX 4090 (1 GPU) | ~1,000–2,500 M keys/s |
| 4× RTX 4090 | ~4–10 B keys/s |

This implementation is a clean research baseline — not hand-tuned to profanity2 /
ProVanity levels (~2–3 B keys/s per RTX 4090). Further gains come from:

- PTX/SASS tuning and register blocking
- Larger batch sizes and persistent kernels
- Precomputed point tables for `+G` additions
- SIMD/warp-level parallelism on hash + compare

## Security

- All keys are generated locally; nothing is sent to a server.
- Use `--prefix` patterns of 4–6 hex chars for quick tests; 7+ chars take minutes
  to hours depending on GPU count.
- Never share private keys. Verify addresses before sending funds.

## Files

| File | Purpose |
|------|---------|
| `keccak256.cuh` | Device/host Keccak-256 (Ethereum) |
| `vanity_evm_cuda.cu` | Kernel + multi-GPU host launcher |
| `Makefile` | Build rules |

## Difficulty reference (EVM, hex)

| Pattern length | Expected attempts | 1× RTX 4090 (~2B/s) |
|----------------|-------------------|---------------------|
| 4 hex chars | 65,536 | <1 ms |
| 5 hex chars | ~1M | ~0.5 ms |
| 6 hex chars | ~16M | ~8 ms |
| 7 hex chars | ~268M | ~130 ms |
| 8 hex chars | ~4.3B | ~2 s |
