# CUDA Bitcoin legacy vanity generator (multi-GPU)

High-throughput **Bitcoin P2PKH (legacy `1...`)** vanity search on NVIDIA GPUs.
Uses incremental EC (`P += G`) like profanity/BitCrack, with hash160 + base58check
in the hot loop.

## Build

```bash
make -C cuda/vanity              # builds vanity-btc
make -C cuda/vanity CUDA_ARCH=sm_89   # RTX 4090
```

Host self-test (no GPU):

```bash
make -C cuda/vanity self-test-host-btc
```

## Usage

```bash
# All GPUs on the pod
./cuda/vanity/vanity-btc --prefix 1Love --devices all

# Prefix + suffix
./cuda/vanity/vanity-btc --prefix 1CAFE --suffix BTC

# Tune throughput (defaults: 1024 blocks × 256 threads × 512 iters ≈ 134M keys/launch/GPU)
./cuda/vanity/vanity-btc --prefix 1Test --blocks 2048 --iters 1024
```

Output JSON includes `address`, `private_key_hex`, `private_key_wif`, and `keys_per_sec`.

## Multi-GPU / multi-pod

- **Within one pod**: `--devices all` — one host thread per GPU, disjoint key subspaces.
- **Across pods**: run the same command on each pod with different patterns, or rely on
  random key seeding (`gpu_id`, `thread_id`, `counter`) so pods rarely collide.

## Performance tuning

If you're seeing only ~60M keys/s across pods, check:

| Issue | Fix |
|-------|-----|
| Running EVM binary | Use `vanity-btc`, not `vanity-evm` |
| Small launch config | Increase `--blocks` and `--iters` (try `2048` / `1024`) |
| 1 GPU per pod | Expected; 4× RTX 4090 pod ≈ 2–4B keys/s |
| Base58 overhead | BTC legacy is ~3–5× slower per key than EVM hex compare |

Expected single-GPU throughput (legacy P2PKH):

| GPU | Approx. keys/s |
|-----|----------------|
| RTX 3090 | 300–800M |
| RTX 4090 | 500M–1.2B |
| RTX 5090 | 800M–1.5B |

## Difficulty (base58)

Each extra character ≈ **58×** harder.

| Prefix length | Expected attempts | 1× RTX 4090 (~800M/s) |
|---------------|-------------------|------------------------|
| `1` + 3 chars | ~195K | <1 ms |
| `1` + 4 chars | ~11M | ~14 ms |
| `1` + 5 chars | ~656M | ~0.8 s |
| `1` + 6 chars | ~38B | ~48 s |

## Files

| File | Purpose |
|------|---------|
| `vanity_btc_cuda.cu` | BTC legacy kernel + multi-GPU host |
| `base58.cuh` | Device/host base58check |
| `vanity_evm_cuda.cu` | EVM generator (optional) |

## Security

Keys are generated locally. Never share WIF or hex private keys.
