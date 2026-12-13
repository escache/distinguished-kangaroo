# Weak-entropy research

Recovering Bitcoin private keys from wallets that were generated with a broken
random number generator. Unlike the [kangaroo workstream](Kangaroo-and-C-Theory.md),
this one actually works — the constraint is that the vulnerable wallets found so
far have already been drained.

The approach: model a broken PRNG's keystream, enumerate its (small) seed space,
derive the resulting addresses, and test their hash160 against an index of funded
addresses.

## The family registry

`weak_entropy_families.py` holds a `FAMILIES` registry mapping each PRNG to a
keystream model. `scan_weak_entropy_families.py --list` prints them:

| Family | Seed bits | Verified against | What it models |
| --- | --- | --- | --- |
| `java_util_random` | 41 | OpenJDK 17 | `java.util.Random.nextBytes` (48-bit LCG) |
| `java_sha1prng` | 41 | OpenJDK 17 | SUN SHA1PRNG after a low-entropy `setSeed` |
| `glibc_rand` | 32 | glibc 2.35 | `rand()`/`random()` TYPE_3, truncated to bytes |
| `minstd_rand0` | 31 | libstdc++ 11 | `std::minstd_rand0` (Lehmer a=16807) |
| `minstd_rand` | 31 | libstdc++ 11 | `std::minstd_rand` (Lehmer a=48271) |
| `avr_libc_rand` | 31 | libstdc++ 11 | avr-libc `rand()` behind Arduino `random()` |
| `php_mt_rand` | 32 | PHP 8.1 | PHP 7.1+ `mt_rand()` byte fill |
| `php_mt_rand_legacy` | 32 | PHP 8.1 (`MT_RAND_PHP`) | PHP < 7.1 `mt_rand()` — broken twist and bad range scaling |
| `phpcoinaddress_legacy` | 32 | PHP 8.1 (`MT_RAND_PHP`) | PHPCoinAddress `create_key_pair()` on PHP < 7.1 |
| `phpcoinaddress_modern` | 32 | PHP 8.1 | PHPCoinAddress `create_key_pair()` on PHP ≥ 7.1 |
| `v8_mwc1616` | 32 | — | Legacy Chrome `Math.random()` (MWC1616) — the Randstorm class |
| `dotnet_system_random` | 32 | Mono 6 | `System.Random` (Knuth subtractive, `TickCount` seed) |
| `sha256_unix_seconds` | 31 | — | `sha256(str(unix_seconds))` used directly as the key |
| `sha256_unix_millis` | 41 | — | `sha256(str(unix_millis))` used directly as the key |

The "verified against" column is the point: each model was checked against the
real runtime that it claims to imitate, so a sweep tests a hypothesis about
software rather than a guess.

## Milk Sad and Profanity

Two families get dedicated tooling because their seed spaces are exactly 2^32.

**Milk Sad (CVE-2023-39910)** — libbitcoin's `bx seed` seeded `std::mt19937` from a
32-bit clock value and fed the output into BIP39.

| File | Role |
| --- | --- |
| `weak_entropy_prng.py` | The libbitcoin `std::mt19937` path; builds the `weak_entropy_gen` C++ helper |
| `weak_entropy_gen.cpp` | Native MT19937 producing libbitcoin-compatible entropy |
| `weak_entropy_wallet.py` | BIP39/BIP44/49/84 derivation to P2PKH, P2SH and P2WPKH |
| `weak_entropy_cluster.py` | The 256-bit Milk Sad cluster's P2SH offsets |
| `derive_milksad_addresses.py` | Shardable CSV export across the 2^32 seed space |

**Profanity** — the Ethereum vanity generator whose `mt19937_64` seed expansion is
also 32-bit bounded. Scanners live in `rust/profanity_scan/` with CUDA kernels in
`rust/profanity_scan/cuda/` (`profanity_cuda.cu`, `milksad_cuda.cu`,
`milksad_bip39_cuda.cu`, `lowkey_cuda.cu`).

## Scanners

```bash
# List the modelled families
python3 scan_weak_entropy_families.py --list

# Sweep one family against a hash160 index
python3 scan_weak_entropy_families.py --families php_mt_rand_legacy \
    --seed-start 0 --count 200000 --index data/hash160.bin

# Milk Sad derivation and API-backed scanning
python3 derive_milksad_addresses.py --anchors -o output/milksad_anchors.csv
python3 scan_weak_entropy_addresses.py --method milksad --count 10000

# Hunt weak PRNG usage in wallet source on GitHub
python3 scan_weak_entropy_repos.py

# Build the funded-address index the GPU scanners test against
python3 build_loyce_index.py
```

`verify_scan_hits.py` exists because an early sweep reported "recoverable" hits
that were address-type mismatches. It re-derives each candidate and checks the
address type before anything is called a recovery.

## GPU scanners

`cuda/weak_entropy_cuda.cu` runs the whole chain on the GPU: seed → keystream →
`k·G` → hash160 → Bloom filter and sorted index lookup.

```bash
nvcc -O3 -arch=sm_120 -o weak_entropy_cuda cuda/weak_entropy_cuda.cu
./weak_entropy_cuda --self-test
./weak_entropy_cuda --family php_mt_rand_legacy --count 4294967296 \
    --index loyce.idx --out hits.jsonl
```

The family dispatch in `cuda/weak_entropy_keystreams.cuh` mirrors the Python
registry, and `tests/test_weak_entropy_cuda_port.py` asserts the two produce
byte-identical keystreams. `cuda/validate_keystreams.py` does the same check
against a live binary:

```bash
python3 cuda/validate_keystreams.py \
    --cmd "./weak_entropy_cuda --dump-keys --family {family} ..."
```

Sweep orchestration: `cuda/run_bounded.sh`, `cuda/run_sweeps.sh`.

## Results so far

`output/PUZZLE_STATUS_NOTE.md` (on the
The [research-console retraction](Evidence-and-Claims.md) records
the honest summary: the scanners do recover keys, but only for already-drained
weak-entropy wallets. No live funds have been found.

The offset-0 Profanity sweep over the full 2^32 space returned zero hits against
the funded-address index. Two open branches extend the hypothesis rather than
abandoning it:

* [`cursor/profanity-offset-grind-8a23`](Branch-cursor-profanity-offset-grind-8a23.md)
  adds offset grinding (`base + i`) so keys at small offsets from the MT19937-64
  base seed are covered.
* [`Weak-Entropy-Research`](Weak-Entropy-Research.md)
  models each puzzle key as a fresh 256-bit `mt19937_64` draw and searches for a
  seed whose output chain matches the known puzzle keys nibble by nibble.

## The 2009 keygen question (Block 1)

"Can Block 1's key be reproduced by starting a chain the way mainnet was started?"
No: the coinbase key came from the wallet's CSPRNG, so a replay reproduces the
block and not the key. The version of the question that is testable is whether
the 2009 *generator* was enumerable, and
`research/scans/scan_block1_keygen_seeds.py` tests exactly that — it walks a
wall-clock window, runs every clock value through each verified family plus six
naive "timestamp is the key" shapes, and matches the derived pubkeys against all
~209 early coinbase pubkeys in `output/chain_relationship_map.json` at once.

```bash
python3 scan_block1_keygen_seeds.py --window-seconds 600        # around block 1
python3 scan_block1_keygen_seeds.py --center 1231238085 --window-seconds 231580
python3 scan_block1_keygen_seeds.py --center 1224509400 --window-seconds 6960600 --workers 8
python3 scan_block1_keygen_seeds.py --self-test                 # plant and recover
```

What it cannot cover is the real path: v0.1's `CInit` seeds OpenSSL with
`RAND_screen()` plus a SHA-256 of a 250 KB `HKEY_PERFORMANCE_DATA` blob before
`EC_KEY_generate_key` draws the key, and machine state of that size has no seed
space to enumerate. Reports: `output/block1_keygen_seed_sweep*.{json,md}`; all
three committed runs are null, the widest being 2008-08-01 → 2009-01-09 at 1s
stride (250,581,618 candidate keys).

## Linear structure without a seed

Seed sweeps only reach generators whose seed space is enumerable.
`research/analysis/search_early_key_relations.py` attacks the same question with no
seed at all: a counter or LCG-style generator leaves `α·k_i + β·k_j + γ ≡ 0 (mod n)`
with small coefficients, which is visible on the public points as
`α·P_i + β·P_j + γ·G = ∞`. It sweeps that over the early-2009 point set — 205
coinbase pubkeys, the two puzzle targets, and 102 nonce points recovered from early
coinbase spends — plus a tiny-scalar test (`P == γ·G`) per point.

```bash
python3 search_early_key_relations.py --grid 4 --gamma-bits 20 --deep-gamma-bits 34
```

A hit among coinbase keys would collapse the whole set to one ECDLP; a hit among
nonce points yields the signer key outright. The committed run
(`output/early_key_relations.{json,md}`) is null over 48,154 point pairs and
3,081,856 coefficient combinations, with `|γ| ≤ 2^20` (2^34 for the tiny-scalar
test). Pairs sharing an x-coordinate are skipped: a nonce point is recovered from
`r` alone, so both parities are in the set and `P`/`−P` would report trivially.

### Focused wide-grid pass

The all-pairs sweep is quadratic, so its coefficient grid has to stay narrow. `--focus`
spends the same budget on the two pair sets with the highest prior instead, which
affords `|α|,|β| ≤ 64`:

* every nonce point against **the pubkey that signed with it**. This is exactly the
  Aranyn/#160 construction — a nonce derived from the wallet key (`k = α·d + γ`) — and
  a hit hands over that wallet key with no ECDLP at all.
* Block 1's coinbase key against every other point in the set.

```bash
python3 search_early_key_relations.py --focus --grid 64 --gamma-bits 20
```

The run also reports whether any `r` repeats across the harvest, since a reused nonce
gives up the key by hand. `output/early_key_relations_focus.{json,md}` is null: 446
pairs, 7,307,264 coefficient combinations, and all 51 early coinbase signatures use a
distinct `r`. So the 2009 wallets did not derive their nonces from their keys the way
the puzzle signatures do.

## Documentation

`docs/WEAK_ENTROPY_METHODS.md` is the reference write-up; the sweep reports live
in `output/weak_entropy_*.md` and `output/profanity_cuda_sweep.md`.

## Ethics

`CONTRIBUTING.md` treats the puzzle and Block 1 targets as public challenges, and
requires that any recovered key be verified by pubkey or address derivation and
that the decomposition path be documented for reproducibility. The weak-entropy
scanners point at third-party wallets, so the same discipline plus
responsible-disclosure judgement applies — which is what `verify_scan_hits.py`
enforces mechanically.
