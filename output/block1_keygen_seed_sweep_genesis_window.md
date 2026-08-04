# 2009 key-generation seed sweep (Block 1 and early coinbases)

Re-mining genesis/block 1 reproduces the block, not the wallet key: the coinbase key comes from the wallet CSPRNG and is independent of every chain input.

Claim tested: the 2009 wallet key was produced by a clock-seeded PRNG, so replaying the generator (not the chain) reproduces the key.

## Sweep

- Centre: `1231238085` (2009-01-06T10:34:45+00:00)
- Window: ±231580s, stride 1s
- Pubkey targets: 209
- Candidate keys tested: 8,336,898 in 1034.5s

| Hypothesis | Seed unit | Keys |
|---|---|---|
| `java_util_random` | ms | 463,161 |
| `java_sha1prng` | ms | 463,161 |
| `glibc_rand` | s | 463,161 |
| `minstd_rand0` | s | 463,161 |
| `minstd_rand` | s | 463,161 |
| `avr_libc_rand` | s | 463,161 |
| `php_mt_rand` | s | 463,161 |
| `php_mt_rand_legacy` | s | 463,161 |
| `phpcoinaddress_legacy` | s | 463,161 |
| `phpcoinaddress_modern` | s | 463,161 |
| `sha256_unix_seconds` | s | 463,161 |
| `sha256_unix_millis` | ms | 463,161 |
| `raw_unix_seconds` | s | 463,161 |
| `sha256_unix_be32` | s | 463,161 |
| `sha256_unix_le32` | s | 463,161 |
| `sha256_unix_le64` | s | 463,161 |
| `sha256_iso_utc` | s | 463,161 |
| `double_sha256_unix_seconds` | s | 463,161 |

## Not covered

- **OpenSSL md_rand pool seeded by RAND_screen() + RandAddSeed(true)** — Bitcoin v0.1's CInit seeds OpenSSL with a screen scrape and a SHA-256 of a 250 KB HKEY_PERFORMANCE_DATA blob (credited min(nSize/500, 32) bytes), on top of OpenSSL's own RAND_poll. The pool input is machine state, not a clock value, so there is no seed space to enumerate.
  - Would change it: Evidence that a specific early wallet ran with a degenerate pool (e.g. a build where RAND_poll failed and only QueryPerformanceCounter was credited), which would reduce the space to a counter sweep of the kind this program already runs.
- **Debian OpenSSL CVE-2008-0166 (32,768 keys per arch)** — Enumerable in principle, but requires the broken OpenSSL build to reproduce; not modelled in this repo.
  - Would change it: A verified reimplementation of the patched generator, diffed against the real build.

## Result

No early coinbase pubkey (Block 1 included) is reachable from any verified weak-PRNG family or naive timestamp derivation over the searched window. The weak-generator hypothesis is unsupported in that range; the real v0.1 entropy path remains non-enumerable.

Machine-readable: `output/block1_keygen_seed_sweep_genesis_window.json`
