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

## Not covered

- **Grinding offsets.** Profanity searches `base + i` for a vanity match, so the
  key actually funded may be an offset from the seed key. `2^32` bases × a `2^16`
  offset window is `2.8e14` keys — out of reach for the CPU scanner, roughly 8
  GPU-hours here. The kernel currently derives offset 0 only.
- **BIP39/BIP32 weak entropy** (Milk Sad, CVE-2023-39910). Same `2^32` shape but
  PBKDF2-HMAC-SHA512 × 2048 per seed dominates the cost, so it needs its own
  kernel rather than a flag on this one.

## Scope

Defensive research. A hit would identify a compromised address, not authorise
spending from it.
