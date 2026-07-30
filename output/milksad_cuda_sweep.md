# Milk Sad weak-seed sweep — exhaustive, GPU

Full enumeration of the Milk Sad / libbitcoin-explorer `bx` 32-bit seed space
(CVE-2023-39910) against every funded Bitcoin address, on a single RTX 5090.

Unlike Profanity, this bug has confirmed Bitcoin losses (~$900k), so a hit here
was a real possibility rather than a cross-chain long shot.

## Result

**No Milk Sad seed, on either derivation path, controls a funded Bitcoin
address.**

| | Raw entropy (`bx ec-new`) | BIP39 (`bx mnemonic-new`) |
|---|---|---|
| Seed space | `2^32`, fully enumerated | `2^32`, fully enumerated |
| Keys per seed | 1 | 3 (`m/44'`, `m/49'`, `m/84'`) |
| Variants per key | comp P2PKH, uncomp P2PKH, P2SH-P2WPKH | same |
| hash160 comparisons | `12,884,901,888` | `38,654,705,664` |
| Hits | **0** | **0** |
| Throughput | 94.7 M seeds/s | 0.92 M seeds/s |
| Wall time | 45 s | 1.29 h |
| Cost | <$0.01 | $1.28 |

Address index: 50,666,337 unique funded hash160s (loyce.club, 2026-07-28).
GPU: RTX 5090 @ $0.99/hr.

The BIP39 path is 100× slower per seed because PBKDF2-HMAC-SHA512 × 2048 is
4096 SHA-512 compressions per seed, plus five BIP32 CKDpriv steps (each an
HMAC-SHA512, two of them non-hardened and so requiring a point multiply) per
purpose.

## Method

- `rust/profanity_scan/cuda/mt19937_32.cuh` — `std::mt19937` seeded with the
  truncated 32-bit clock value, drawn through
  `uniform_int_distribution<uint16_t>(0, 255)`, which is what libbitcoin 3.x
  did. The distribution rejects draws ≥ `2^32 - (2^32 mod 256)`, so the scanner
  budgets 64 outputs per seed and reports any seed that exceeds it (none did).
- `milksad_cuda.cu` — entropy reduced mod `n` and used directly as the private
  key. This is `bx ec-new` fed from `bx seed`.
- `milksad_bip39_cuda.cu` — entropy → 24-word BIP39 mnemonic →
  PBKDF2-HMAC-SHA512(mnemonic, `"mnemonic"`, 2048) → BIP32 master →
  `m/{44',49',84'}/0'/0'/0/0`. This is the path the documented thefts used.

Both share `secp256k1_cuda.cuh` (field arithmetic, fixed-base comb, SHA-256,
RIPEMD-160, Bloom filter over a sorted packed index) with the Profanity scanner.

## Validation

Every layer was pinned to an independent implementation before the sweep:

1. **Primitives.** `--selftest` checks SHA-512, HMAC-SHA-512 and
   PBKDF2-HMAC-SHA512 (2048 rounds, 200-byte password, exercising the RFC 2104
   long-key rule) against Python `hashlib`/`hmac` digests. 3/3 exact.
2. **Entropy.** Seed 0 gives
   `8c97b7d89adb8bd86c9fa562704ce40ef645627acacf877a9164ecd6125616a5`, the
   published Milk Sad test vector, and mnemonic `milk sad wage cup reward …`.
3. **Full derivation.** Seed 0's BIP32 seed, `m/44'/0'/0'/0/0` private key and
   all three addresses match `weak_entropy_wallet.milksad_addresses` exactly
   (`14gpRQ9W97CRYFYg2AMqJq7MG9QCXK2uSD`,
   `3G63NJKRAYhHxFVxdU6fHmEsEA5d8Mxv6Q`,
   `bc1qr6tcumk2mzqdrejwc2nl6z9n62swy0rle2f7gv`).
4. **Detection at production scale.** The 18 hash160s that seeds 0–2 derive to
   (9 raw, 9 BIP39) were spiked into a copy of the 50.67M-record index. Each
   scanner then swept against the spiked copy and returned **exactly 9 hits,
   zero false positives**. This is what makes the 0 meaningful: the lookup
   finds a needle in the real haystack, so an empty result is an absence of
   funded keys rather than a broken index.

The production sweeps ran against the clean, unspiked index.

### A miscompilation worth recording

The standard 16-word ring message schedule for SHA-512 is ~1.8× faster than
`w[80]`, but under nvcc 12.8 / `-arch=sm_120` it silently corrupts the scanner
kernel — `--verify` returned the wrong *mnemonic* for seed 0, i.e. state
computed before any SHA-512 call, while the identical code passed `--selftest`
in a small kernel. Both `w[i & 15]` and a fully index-literal 5×16 form
reproduced it. The scanner keeps the slower schedule; the selftest vectors are
the guard if this is revisited.

Had the sweep been run on the fast build, it would have returned 0 hits for the
wrong reason. The spiked-index control is what caught it.

## Reproduce

```bash
python3 build_loyce_index.py blockchair_bitcoin_addresses_and_balance_LATEST.tsv.gz loyce.idx -j 8

nvcc -O3 -arch=sm_120 -o milksad_cuda       rust/profanity_scan/cuda/milksad_cuda.cu
nvcc -O3 -arch=sm_120 -o milksad_bip39_cuda rust/profanity_scan/cuda/milksad_bip39_cuda.cu

./milksad_bip39_cuda --selftest
./milksad_cuda --verify && ./milksad_bip39_cuda --verify
./milksad_cuda       --index loyce.idx --out milksad_raw_hits.jsonl
./milksad_bip39_cuda --index loyce.idx --out bip39_hits.jsonl
```

## Not covered

- **Non-zero address indices.** Only `…/0/0` is derived per purpose. Wallets
  restored from a Milk Sad mnemonic would have funded `…/0/i` and `…/1/i` for
  small `i`; each extra index costs one more point multiply per seed, so a
  20-address gap scan is ~20× this run.
- **Passphrases.** `mnemonic_to_seed` is run with an empty passphrase only.
- **Other libbitcoin entropy sizes.** `bx seed` also emits 16- and 24-byte
  entropy (12- and 18-word mnemonics); only the 32-byte/24-word default is
  swept.
- **P2WSH and taproot.** Not derivable from a single-key hash160, and skipped
  when the index is built (~8.9M of the 59.6M dump rows).

## Scope

Defensive research. A hit would identify a compromised address, not authorise
spending from it.
