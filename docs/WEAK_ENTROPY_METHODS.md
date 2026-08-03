# Weak-entropy key generation methods

The Milk Sad tooling in this repo (`weak_entropy_prng.py`, `derive_milksad_addresses.py`)
covers exactly one failure: libbitcoin's `std::mt19937` seeded from a 32-bit clock
(CVE-2023-39910).  `weak_entropy_families.py` adds the other PRNG families that wallet
software has actually shipped, each modelled well enough to enumerate the keys it
produced.

Every family is a `keystream(seed, nbytes)` function registered in
`weak_entropy_families.FAMILIES`, so a new one only has to be written once to become
searchable by `scan_weak_entropy_families.py`.

## Families

| Family id | Software / shape | Seed space | Verified against |
|---|---|---|---|
| `java_util_random` | `new Random(currentTimeMillis()).nextBytes()` — 48-bit LCG | ~2^41 per year of clock | OpenJDK 17 |
| `java_sha1prng` | `SecureRandom.setSeed(low entropy)` then `nextBytes()` | ~2^41 per year | OpenJDK 17 |
| `glibc_rand` | `srand(time(NULL)); key[i] = rand() & 0xff` | 2^32 | glibc 2.35 |
| `minstd_rand0` | `std::minstd_rand0` (a=16807) — CVE-2024-23660 shape | 2^31 | libstdc++ 11 |
| `minstd_rand` | `std::minstd_rand` (a=48271) | 2^31 | libstdc++ 11 |
| `avr_libc_rand` | Arduino `random()` in DIY seed generators | ≤2^31, usually ≪ | libstdc++ 11 (same Lehmer stream) |
| `php_mt_rand` | PHP ≥7.1 `mt_rand()` byte fill | 2^32 | PHP 8.1 |
| `php_mt_rand_legacy` | PHP <7.1 `mt_rand()` — broken twist + bad range scaling | 2^32 | PHP 8.1 (`MT_RAND_PHP`) |
| `phpcoinaddress_legacy` | PHPCoinAddress `create_key_pair()` on PHP 5.x | 2^32 | PHP 8.1 (`MT_RAND_PHP`) |
| `phpcoinaddress_modern` | Same script on PHP ≥7.1 | 2^32 | PHP 8.1 |
| `v8_mwc1616` | Randstorm-era Chrome `Math.random()` (MWC1616) | 2^32 per half | — |
| `dotnet_system_random` | `new Random(Environment.TickCount).NextBytes()` | 2^32, ≪ with known uptime | Mono 6 (.NET compat algorithm) |
| `sha256_unix_seconds` | `sha256(str(time()))` as the key | 2^31 | — |
| `sha256_unix_millis` | `sha256(str(currentTimeMillis()))` as the key | ~2^41 per year | — |

"Verified against" means the Python model reproduces byte-for-byte output captured from
that runtime; the vectors are asserted in `tests/test_weak_entropy_families.py`.

## Two findings worth calling out

**The PHPCoinAddress model in this repo was wrong.**  `weak_entropy_prng.phpcoinaddress_privkey()`
modelled `mt_rand(0, 255)` with the libstdc++ Lemire reduction, which is not what PHP
does in either mode.  For seed 0 it produced
`8b97b7d8…` where real PHP produces `c22f75c0…` (≥7.1) or `7297b726…` (<7.1).  Any earlier
PHPCoinAddress scan therefore searched a keyspace no wallet ever generated.  The function
now delegates to the verified models and defaults to the pre-7.1 twist, which is what the
PHP 5.x deployments of that script ran.

**PHP <7.1 is a separate, unsearched keyspace.**  The pre-7.1 twist uses `loBit(u)` where
MT19937 uses `loBit(v)`, so its stream diverges from textbook MT19937 within the first
few outputs (seed 0: `963932192` vs `1178568022`).  Tooling built around MT19937 — Milk
Sad included — cannot hit those keys.  The range scaling differs too: pre-7.1 scales
`php_mt_rand() >> 1` with floating point (`RAND_RANGE_BADSCALING`) instead of the modern
rejection loop, which biases the low bytes.

## V8 `Math.random()` state recovery

`v8_recover_state()` is not a seed enumeration — it is a direct break.  V8's `Math.random()`
is xorshift128, which is GF(2)-linear, and each returned double exposes the top 52 bits of
`state0`.  Three outputs over-determine the 128-bit state; the recovery solves the linear
system from one 64-value cache block (V8 fills 64 values and hands them out in reverse, so
the block has to be un-reversed first).

The consequence for wallets: anything else the page derived from `Math.random()` in the
same tab — a "random" filename, a session id, a shuffled word list, a nonce — leaks the
generator state, and every key generated before or after that point is reproducible.  The
test predicts 136 subsequent `Math.random()` values from node 20 exactly.

```python
from weak_entropy_families import v8_recover_state, v8_math_random_sequence

state = v8_recover_state(observed_values[:64])   # 64 doubles seen by the page
future = v8_math_random_sequence(*state, 1000)   # every later draw
```

## Scanning

```bash
# what is available
python3 scan_weak_entropy_families.py --list

# a 2^18 slice of the pre-7.1 PHP keyspace against a local hash160 index
python3 build_loyce_index.py loyce_addresses.txt data/hash160.bin
python3 scan_weak_entropy_families.py --families php_mt_rand_legacy \
    --seed-start 0 --count 262144 --index data/hash160.bin

# clock-seeded families over a calendar range, checked live (small runs only)
python3 scan_weak_entropy_families.py --families sha256_unix_seconds \
    --time-range 2013-01-01 2013-01-08 --stride 3600 --api

# also derive the BIP39/BIP44/49/84 tree from the weak bytes (Milk Sad shape)
python3 scan_weak_entropy_families.py --families java_util_random \
    --time-range 2014-01-01 2014-01-02 --stride 1000 --bip39 --index data/hash160.bin
```

Each candidate key is checked as P2PKH (compressed and uncompressed), P2SH-P2WPKH and
P2WPKH; `--bip39` adds BIP44/49/84 first-receive addresses.  Results land in
`output/weak_entropy_families_scan.{json,md}`.

The index matcher is memory-mapped, so a full loyce.club dump can be used without loading
it into RAM.  With `coincurve` installed the derivation runs at roughly 20-30k
addresses/sec per core; the pure-Python fallback is about 10x slower.

## Targeting the 2009 coinbase keys

`scan_block1_keygen_seeds.py` points the same families at pubkeys instead of an
address index: it sweeps a wall-clock window through every clock-anchored family plus
six naive "timestamp is the key" derivations and matches against all early coinbase
pubkeys known to the repo, Block 1 included.  It answers the "reproduce the key by
replaying the chain start" question in the only form that is testable — replaying the
*generator* — and its report states plainly what stays out of reach: Bitcoin v0.1 fed
OpenSSL `RAND_screen()` plus a SHA-256 of a 250 KB `HKEY_PERFORMANCE_DATA` blob before
`EC_KEY_generate_key` drew the key, and that pool has no enumerable seed space.

```bash
python3 scan_block1_keygen_seeds.py --window-seconds 600
python3 scan_block1_keygen_seeds.py --self-test
```

## Detection-only (no enumerable model yet)

| Method | Why it is not enumerated here | Detector |
|---|---|---|
| Go `math/rand` | Before Go 1.20 an unseeded generator uses seed 1 and is fully deterministic, but reproducing it needs Go's 607-entry cooked state table | `go_math_rand` pattern |
| Debian OpenSSL (CVE-2008-0166) | Keyspace is only 32,768 PIDs per architecture, but reproducing it needs the broken OpenSSL build | — |
| Dart `Random()` | Cake Wallet-era weakness; no Dart runtime available to verify a model against | `dart_random_insecure` pattern |
| Randstorm browser pools | jsbn `SecureRandom` mixes `Math.random()` with mouse timing; the effective space depends on the page | `js_math_random_wallet` pattern |
| Python `random` | MT19937 seeded from time, and state-recoverable from 624 outputs | `python_random_key` pattern |

`scan_weak_entropy_repos.py` grew detectors for these plus `java.util.Random`,
`SecureRandom.setSeed()`, .NET `System.Random`, timestamp/UUID-hash keys and Arduino
`randomSeed()`, and curated entries for bitaddress.org, brainwalletX and the
`trustwallet/wallet-core` 3.1.0 tag.

## Adding a family

1. Implement the keystream exactly as the vulnerable software produced key bytes.
2. Capture ground truth from the real runtime and assert it in
   `tests/test_weak_entropy_families.py` — a model that has never been diffed against the
   runtime searches the wrong keyspace, which is precisely how the PHPCoinAddress model
   above went unnoticed.
3. Register it in `FAMILIES` with the seed space that actually has to be searched.
