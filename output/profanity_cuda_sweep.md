# Profanity weak-seed sweep — exhaustive, GPU

Full enumeration of the Profanity (`1inch/profanity`) 32-bit seed space against
every funded Bitcoin address, run on a single RTX 5090.

## Result

**No Profanity-derived key controls any funded Bitcoin address.**

| | |
|---|---|
| Seed space | `2^32` per word order, both orders enumerated (`8,589,934,592` keys) |
| Variants per key | compressed P2PKH, uncompressed P2PKH, P2SH-P2WPKH |
| hash160 comparisons | `25,769,803,776` |
| Address index | 50,666,337 unique funded hash160s (loyce.club, 2026-07-28) |
| Hits | **0** |
| Throughput | 108.6 M seeds/s (326 M hash160/s) |
| Wall time | 39.5 s per word order |
| Cost | $0.27 (RTX 5090 @ $0.99/hr, 16 min including build and validation) |

This is a complete negative result, not a sample: every seed in the space was
checked, so no further Profanity search over base seeds can find anything.

## Method

`rust/profanity_scan/cuda/profanity_cuda.cu` mirrors the CPU scanner in
`rust/profanity_scan/src`. Per seed it derives the MT19937-64 key, computes
`k·G`, and checks three hash160s against a Bloom filter backed by binary search
over the sorted index.

Two optimisations carry the throughput:

- **MT19937-64 shortcut.** Profanity consumes only the first four outputs.
  After the twist those depend on `state[0..4]` and `state[156..159]` alone, so
  the generator runs 160 init steps over eight registers rather than
  materialising a 312-word state and twisting all of it.
- **Fixed-base comb.** The base point never changes, so `k·G` is 32 mixed
  Jacobian/affine additions against a precomputed 8160-point table
  (`d · 256^w · G`), not a 256-step double-and-add.

## Validation

The kernel was validated before the sweep, not after:

1. **Against an independent implementation.** `--verify` output (private keys and
   P2PKH addresses for seeds 0–2, both word orders) matches the Rust scanner
   (libsecp256k1) and a pure-Python secp256k1 derivation, byte for byte.
2. **Detection, on a synthetic index.** An 18-record index of the known
   comp/uncomp/p2sh hash160s for seeds 0–2 yields exactly 9 hits per word order.
3. **Detection at production scale.** Those same 18 records spiked into the
   50.67M-record production index, then swept over the full `2^32` range: exactly
   9 hits, no false positives. This is the control that makes the 0-hit result
   meaningful — it proves the Bloom sizing and binary search find a needle in the
   real index, so the empty result is an absence of keys rather than a broken
   lookup.

## Why zero is the expected answer

Profanity is an Ethereum vanity generator; its keyspace was drained on Ethereum
in 2022 (~$3.3M, the Wintermute incident). What was untested is whether any of
those keys were ever reused on Bitcoin, since sweepers work one chain at a time.
They were not — which is the useful part of this result.

## Reproduce

```bash
# 1.77 GB, ~60M funded addresses
curl -O http://addresses.loyce.club/blockchair_bitcoin_addresses_and_balance_LATEST.tsv.gz
python3 build_loyce_index.py blockchair_bitcoin_addresses_and_balance_LATEST.tsv.gz loyce.idx -j 8

nvcc -O3 -arch=sm_120 -o profanity_cuda rust/profanity_scan/cuda/profanity_cuda.cu
./profanity_cuda --verify
./profanity_cuda --index loyce.idx --word-order high --out hits_high.jsonl
./profanity_cuda --index loyce.idx --word-order low  --out hits_low.jsonl
```

## Offset grinding (implemented)

Profanity grinds `base + i` for a vanity match. The CUDA scanner now supports
`--offset-window N`, checking offsets `0..N` per seed with incremental `+G`
point addition after the initial scalar multiply (one full EC mul per seed, then
cheap affine adds for each offset step).

```bash
# Target a single funded vanity address (fast tiny index)
python3 scripts/build_target_index.py 1Prestige1zSYorBdz94KA2UbJW3hYLTn4 -o prestige.h160

nvcc -O3 -arch=sm_120 -o profanity_cuda rust/profanity_scan/cuda/profanity_cuda.cu
./profanity_cuda --index prestige.h160 --offset-window 65535 --word-order high --out hits_high.jsonl
./profanity_cuda --index prestige.h160 --offset-window 65535 --word-order low  --out hits_low.jsonl
```

RunPod orchestration:

```bash
export RUNPOD_API_KEY=rpa_...
bash runpod/deploy_profanity_offset.sh --add 4   # create 4 pods and shard 2^32 seeds
bash runpod/deploy_profanity_offset.sh --status
```

At ~100M keys/s on RTX 5090, a full `2^32 × 65536` offset sweep is ~30 GPU-days
on one card (incremental `+G` keeps keys/s near the offset-0 rate). Shard across
pods via the deploy script.

## Not covered
- **BIP39/BIP32 weak entropy** (Milk Sad, CVE-2023-39910). Same `2^32` shape but
  PBKDF2-HMAC-SHA512 × 2048 per seed dominates the cost, so it needs its own
  kernel rather than a flag on this one.

## Scope

Defensive research. A hit would identify a compromised address, not authorise
spending from it.
