# Exhaustive 32-bit seed scan: archived Mother five-draw layout

The archived `eliptic-2.1.0.tgz` implementation uses a 32-bit seed to
initialize Marsaglia's Mother state. Its source draws five 32-bit words for a
148-bit multiplier, masking the top word to 20 bits. This experiment applies
the working puzzle mask `2^(N-1) | (source_key & (2^(N-1)-1))`, with the first
five-draw output assigned to puzzle #1.

Source: https://ftp.funet.fi/pub/crypt/cryptography/asymmetric/elliptic/eliptic-2.1.0.tgz

`research/analysis/marsaglia_mother_full_seed_scan.c` was compiled with
`cc -O3 -std=c11`. Its first 65,536-seed counts matched the independent Python
implementation exactly (53 seeds match through #5, zero through #6). Four
contiguous, nonoverlapping chunks covered `[0, 2^32)`; every job exited zero.

| Exact prefix through puzzle | Matching seed values |
|---:|---:|
| 1 | 4,294,967,296 |
| 2 | 2,147,457,462 |
| 3 | 536,863,626 |
| 4 | 67,111,392 |
| 5 | 4,196,182 |
| 6 | 131,622 |
| 7 | 2,018 |
| 8 | 22 |
| 9 | **0** |

All later exact-prefix counts are also zero. The upper seed bit is ignored by
the source initializer, so the upper half of the scan duplicates the lower half;
the repeated chunk counts provide a consistency check.

**Conclusion:** No 32-bit seed in the full source seed space produces even the
first nine known puzzle keys under this exact draw schedule, word order, index
origin, 32-bit C arithmetic, and mask. This excludes that complete model; it
does not exclude a different wallet, a different draw schedule, hashing, or a
different mask.

Input CSV SHA-256: `d8f84ac0c35bc4f10b163ed9ee6b21538a393d943e734fdca8726d846b23b7c4`.
C source SHA-256: `31dd5ade1e9cc08d534da67b0fa72a47a8c60b1d4bb948c0dbab4ff2de442730`.
Python cross-check SHA-256: `3b24400871e14fd12656b75da0eba493eeb367afb15bc01e8bb51c31b85228cd`.
