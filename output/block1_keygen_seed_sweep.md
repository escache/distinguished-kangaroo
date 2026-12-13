# 2009 key-generation seed sweep (Block 1 and early coinbases)

Re-mining genesis/block 1 reproduces the block, not the wallet key: the coinbase key comes from the wallet CSPRNG and is independent of every chain input.

Claim tested: the 2009 wallet key was produced by a clock-seeded PRNG, so replaying the generator (not the chain) reproduces the key.

## Sweep

- Centre: `1231469665` (2009-01-09T02:54:25+00:00)
- Window: ±600s, stride 1s
- Pubkey targets: 209
- Candidate keys tested: 21,618 in 2.6s

| Hypothesis | Seed unit | Keys |
|---|---|---|
| `java_util_random` | ms | 1,201 |
| `java_sha1prng` | ms | 1,201 |
| `glibc_rand` | s | 1,201 |
| `minstd_rand0` | s | 1,201 |
| `minstd_rand` | s | 1,201 |
| `avr_libc_rand` | s | 1,201 |
| `php_mt_rand` | s | 1,201 |
| `php_mt_rand_legacy` | s | 1,201 |
| `phpcoinaddress_legacy` | s | 1,201 |
| `phpcoinaddress_modern` | s | 1,201 |
| `sha256_unix_seconds` | s | 1,201 |
| `sha256_unix_millis` | ms | 1,201 |
| `raw_unix_seconds` | s | 1,201 |
| `sha256_unix_be32` | s | 1,201 |
| `sha256_unix_le32` | s | 1,201 |
| `sha256_unix_le64` | s | 1,201 |
| `sha256_iso_utc` | s | 1,201 |
| `double_sha256_unix_seconds` | s | 1,201 |

## Not covered

- **OpenSSL md_rand pool seeded by RAND_screen() + RandAddSeed(true)** — Bitcoin v0.1's CInit seeds OpenSSL with a screen scrape and a SHA-256 of a 250 KB HKEY_PERFORMANCE_DATA blob (credited min(nSize/500, 32) bytes), on top of OpenSSL's own RAND_poll. The pool input is machine state, not a clock value, so there is no seed space to enumerate.
  - Would change it: Evidence that a specific early wallet ran with a degenerate pool (e.g. a build where RAND_poll failed and only QueryPerformanceCounter was credited), which would reduce the space to a counter sweep of the kind this program already runs.
- **Debian OpenSSL CVE-2008-0166 (32,768 keys per arch)** — Enumerable in principle, but requires the broken OpenSSL build to reproduce; not modelled in this repo.
  - Would change it: A verified reimplementation of the patched generator, diffed against the real build.

## Result

No early coinbase pubkey (Block 1 included) is reachable from any verified weak-PRNG family or naive timestamp derivation over the searched window. The weak-generator hypothesis is unsupported in that range; the real v0.1 entropy path remains non-enumerable.

Machine-readable: `output/block1_keygen_seed_sweep.json`
