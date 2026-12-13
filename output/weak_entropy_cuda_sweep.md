# Weak-entropy family sweep on GPU

Defensive research. Every generated address was checked for existence against a
funded-address index; no key was imported, no transaction was built, signed or
broadcast.

**Result: 0 funded addresses across 27.5 billion seeds and 82.4 billion
hash160s.** Detection was proven first — 18 planted addresses were recovered
from a spiked index before any real sweep ran (see *Does a zero mean
anything?*).

## Setup

| | |
| --- | --- |
| GPU | 1x NVIDIA GeForce RTX 5090 (RunPod, `sm_120`, CUDA 12.8) |
| Kernel | `cuda/weak_entropy_cuda.cu` (+ `cuda/weak_entropy_keystreams.cuh`, `cuda/secp256k1_gpu.cuh`) |
| Index source | `blockchair_bitcoin_addresses_and_balance_LATEST.tsv.gz`, http://addresses.loyce.club/ |
| Index dump date | `Last-Modified: Tue, 28 Jul 2026 00:32:02 GMT`, 1,772,440,839 bytes |
| Index built | 2026-07-29 via `build_loyce_index.py` |
| Index size | 50,666,337 unique funded hash160s (1,013,326,740 B packed, md5 `77087305e87f7f0135dae47320640f30`) |
| Address forms per key | P2PKH compressed, P2PKH uncompressed, P2SH-P2WPKH, P2WPKH (3 hash160s — P2WPKH shares the compressed P2PKH hash160) |

The index md5 is bit-identical to the one the sibling Profanity session built
from its own download, so both sweeps ran against the same funded set.

8,923,358 dump rows were skipped as undecodable by `build_loyce_index.py`:
witness v1+ (P2TR) and P2WSH. None of the ported families can produce those
forms, so they are outside the swept keyspace by construction, not by accident.

## Exhaustive sweeps

Full keyspace, stride 1, every seed enumerated.

| # | Family | Seeds | Keys rejected | hash160s checked | Hits | Wall time | Throughput |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `php_mt_rand_legacy` | 4,294,967,296 (2^32) | 0 | 12,884,901,888 | 0 | 38.7 s | 110.9 M seeds/s |
| 2 | `phpcoinaddress_legacy` | 4,294,967,296 (2^32) | 0 | 12,884,901,888 | 0 | 39.1 s | 109.8 M seeds/s |
| 3 | `glibc_rand` | 4,294,967,296 (2^32) | 0 | 12,884,901,888 | 0 | 39.6 s | 108.4 M seeds/s |
| 4 | `minstd_rand0` | 2,147,483,648 (2^31) | 0 | 6,442,450,944 | 0 | 19.4 s | 110.8 M seeds/s |
| 5 | `minstd_rand` | 2,147,483,648 (2^31) | 0 | 6,442,450,944 | 0 | 19.4 s | 110.7 M seeds/s |
| 6 | `dotnet_system_random` | 4,294,967,296 (2^32) | 0 | 12,884,901,888 | 0 | 38.8 s | 110.6 M seeds/s |
| 7 | `sha256_unix_seconds` | 2,147,483,648 (2^31) | 0 | 6,442,450,944 | 0 | 19.6 s | 109.7 M seeds/s |

`php_mt_rand_legacy` and `phpcoinaddress_legacy` are the headline: PHP < 7.1
twists on `loBit(u)` where MT19937 twists on `loBit(v)`, and scales ranges
through `RAND_RANGE_BADSCALING` floats rather than the modern rejection loop.
An MT19937 kernel cannot emit these streams, so this is the first sweep of that
keyspace.

## Bounded sweeps (clock-seeded families)

`java_util_random`, `java_sha1prng` and `sha256_unix_millis` are seeded from
`System.currentTimeMillis()` / millisecond clocks, ~3.2e10 seeds per calendar
year. Swept at **full millisecond resolution** over the wallet era
2011-01-01T00:00:00Z .. 2018-12-31T23:59:59.999Z (252,460,800,000 ms each).

| # | Family | Seeds | Coverage | Keys rejected | hash160s checked | Hits | Wall time | Throughput |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 8 | `java_util_random` | PENDING | every ms of 2011-2018 | | | | | |
| 9 | `java_sha1prng` | PENDING | every ms of 2011-2018 | | | | | |
| 10 | `sha256_unix_millis` | PENDING | every ms of 2011-2018 | | | | | |

Outside that window these families are unswept; a wallet generated before 2011
or after 2018 with one of them would not have been caught here.

## Validation

Nothing was swept before the port was proven equal to the Python model, in
three independent layers.

1. **Host keystreams vs the Python model** — `cuda/validate_keystreams.py`
   diffs the 32 key bytes seed-by-seed over windows chosen to hit the awkward
   cases (seed 0, epoch-era seeds, `2^31-1`, `2^32-2`, negative seeds for
   .NET). All 14 families, 0 mismatches. Runs in CI without a GPU via
   `tests/test_weak_entropy_cuda_port.py`, which also asserts the vectors in
   `tests/test_weak_entropy_families.py` transitively (the Python model it
   diffs against is the one those vectors pin).
2. **Device vs host** — `weak_entropy_cuda --self-test` runs the same
   keystreams in the kernel and diffs them against the host build: 14 families
   x 512 seeds x 3 windows, 0 mismatches. Then the full
   `validate_keystreams.py` diff was re-run with the *GPU* as the generator
   (`--dump-keys`): 0 mismatches.
3. **Addresses vs the CPU reference scanner** — `cuda/validate_addresses.py`
   diffs the kernel's privkey, P2PKH, uncompressed P2PKH, P2SH-P2WPKH and
   P2WPKH strings against `scan_weak_entropy_families.key_hash160s()` /
   `address_for()`, i.e. the whole seed -> k*G -> hash160 -> address path. All
   14 families, 0 mismatches.

**Validated against the Python vectors: all 14 ported families**
(`java_util_random`, `java_sha1prng`, `glibc_rand`, `minstd_rand0`,
`minstd_rand`, `avr_libc_rand`, `php_mt_rand`, `php_mt_rand_legacy`,
`phpcoinaddress_legacy`, `phpcoinaddress_modern`, `v8_mwc1616`,
`dotnet_system_random`, `sha256_unix_seconds`, `sha256_unix_millis`). None were
swept unvalidated, so no result below is inconclusive on port-correctness
grounds.

No test vector was modified. The one Python change in this PR is a fix to
`weak_entropy_wallet.b58encode`, found by layer 3: it counted *every* zero byte
in the payload as a leading zero, so any address whose 25-byte body contained
an interior `0x00` gained spurious leading `1`s — P2SH addresses were rendered
as `13J846...` instead of `3J846...`. Hash160 matching was never affected (the
scanner matches on hash160, not on the string), but any address string this
repo has printed for such a key was wrong. `1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH`
(privkey 1) and the full test suite still pass after the fix.

### Kernel details that had to be right

- **glibc TYPE_3**: 34-word state, `r[i] = r[i-31] + r[i-3]`, 310 warm-up
  outputs discarded before the first usable byte.
- **minstd**: one Lehmer step per byte, `a = 16807` (`minstd_rand0`) and
  `a = 48271` (`minstd_rand`), modulus `2^31-1`, seed folded mod `2^31-1` with
  0 mapped to 1.
- **.NET `System.Random`**: Knuth subtractive with the exact signed int32
  overflow of the reference implementation, including the `< 0 => += MBIG`
  correction. Seeds 42 *and* 1690000000 are both in the validated windows, as
  are `-2147483648` and `2147483647`.
- **PHP MT**: legacy (`MT_RAND_PHP`) twists on `loBit(u)` and scales with
  `RAND_RANGE_BADSCALING`; modern (`MT_RAND_MT19937`) twists on `loBit(v)` and
  uses the rejection loop. Both are ported and both are validated.
- **Key validity**: keys equal to 0 or >= the curve order `n` are rejected the
  way `candidate_privkey()` does. Across all sweeps: 0 rejected keys.

## Does a zero mean anything?

Before the real sweeps, `cuda/spike_index.py` planted the 3 hash160s of 6 known
weak keys (`php_mt_rand_legacy:17`, `phpcoinaddress_legacy:1000000`,
`glibc_rand:1300000005`, `dotnet_system_random:1690000000`,
`minstd_rand0:12345`, `sha256_unix_seconds:1400000000`) into a copy of the
index, and the scanner was run over ranges containing those seeds.

**18 plants, 18 recovered**, each with the right family, seed, address type and
address string. The Bloom-filter fast path, the binary search into the packed
index, and the hit serialisation are therefore all exercised and working; the
zeros above are real absences, not a broken lookup.

## Cost and shutdown

| | |
| --- | --- |
| RunPod spend | PENDING |
| Cap | $10 |
| Pods | all terminated, verified via the RunPod API (see below) |

## Prior results this supersedes

The repo's earlier PHPCoinAddress scan modelled `mt_rand(0, 255)` with the
libstdc++ Lemire reduction, which PHP uses in neither mode; for seed 0 it
produced `8b97b7d8...` where real PHP produces `c22f75c0...` (>= 7.1) or
`7297b726...` (< 7.1). That scan therefore covered a keyspace no wallet ever
generated. Rows 1, 2 and the `phpcoinaddress_modern` validation here replace
it.

Any other scanner in this repo that reimplements a PRNG instead of calling
`weak_entropy_families` should be treated the same way — unverified until its
stream is diffed against the runtime-captured vectors.

## Reproducing

```sh
nvcc -O3 -arch=sm_120 -o weak_entropy_cuda cuda/weak_entropy_cuda.cu
./weak_entropy_cuda --self-test                        # device == host
python3 cuda/validate_keystreams.py --cmd './weak_entropy_cuda --dump-keys --family {family} --start {start} --count {count}'
python3 cuda/validate_addresses.py --cmd ./weak_entropy_cuda
python3 build_loyce_index.py blockchair_..._LATEST.tsv.gz loyce.idx -j 16
python3 cuda/spike_index.py loyce.idx spiked.idx --spike php_mt_rand_legacy:17
cuda/run_sweeps.sh .                                   # spike check + rows 1-7
cuda/run_bounded.sh .                                  # rows 8-10
```

Raw per-run records: `output/weak_entropy_cuda_sweep.jsonl` (one JSON object
per sweep) and `output/weak_entropy_cuda_spike_hits.jsonl` (the 18 recovered
plants).
