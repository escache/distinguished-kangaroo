# Historical lagged RNG methods with multiword wallet keys

The earlier direct recurrence check treated one puzzle key as one generator word. This follow-up tests a fixed 256-bit wallet-key assembly from consecutive 16-, 32-, or 64-bit generator words. It applies the hypothesized puzzle transform `P_N = 2^(N-1) + (K_N mod 2^(N-1))`, so only source-word bits strictly below bit `N-1` are used. Both least-significant-word-first and most-significant-word-first assembly are evaluated.

Run `python3 -m research.analysis.archive_rng_wordstream_check_20261020`. Full counts at 1, 8, 16, 32, and 64 observed low bits, with first mismatches and exact word positions, are in `output/archive_rng_wordstream_check_20261020.json`.

| Word width and order | Archive lagged-add recurrence | Matches / tested 8-bit equations |
|---|---|---:|
| 16-bit, least-first | 97/33 | 0/90 |
| 16-bit, most-first | 97/33 | 0/72 |
| 32-bit, least-first | 55/24 | 1/23 |
| 32-bit, most-first | 55/24 | 0/27 |
| 32-bit, least-first | 55/31 alternative indexing | 0/23 |
| 32-bit, most-first | 55/31 alternative indexing | 0/30 |
| 64-bit, either order | 55/24 | 0/0 |

The 16-bit 97/64 and 32-bit 97/33 or 97/64 configurations likewise have many direct contradictions. Some width/lag combinations have **no usable equations** because too few full or partial source words are visible; these remain untested, not rejected. In particular r250's 250/103 and 250/147 XOR recurrences have zero equations in every checked 16/32/64-bit layout.

## Source-code follow-up from `crypt/other/`

The [second archive section](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/other/) contains actual implementations. The [Park–Miller C code](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/other/park-miller-congruential-random-number-generator.c) specifies modulus `2^31-1` and multiplier `16807`. If its outputs were stored as padded 32-bit words, 44 of the 80 fully observed source-word candidates violate its required range, and none of 29 adjacent pairs obey the recurrence. If 31-bit outputs were tightly packed into 8 or 9 words per key, all 85 fully observed words pass the range condition but **none of 33 adjacent pairs** obey the recurrence, under either word order. These are exact rejections of those four direct assembly schedules, conditional on the mask.

The [Jenkins generator](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/other/jenkins-fast-rangen.c) and [Boucher's modified version](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/other/boucher-randgen2.c) use large mutable state and nonlinear table lookups; the visible masked fragments do not give a direct lag equation like the examples above. A separate [Boucher variant](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/other/boucher-randgen5.c) leaves its seed-expansion function undefined, so it cannot be exactly reproduced from that file alone. None of these archive files is linked to the puzzle creator or their wallet.

These exact failures exclude the listed **direct, contiguous wordstream layouts** under the stated mask. They do not exclude a real wallet that hashes or whitens generator words, skips draws, uses another seed per address, or stores key bytes by a different rule. The experiment has not identified the source wallet or narrowed any unsolved interval. A high-value continuation needs a concrete wallet implementation that fixes the number and ordering of raw draws per private key.
