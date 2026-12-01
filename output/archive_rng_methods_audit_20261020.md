# Historical crypto archive: methods applied to the puzzle keys

The [archive index](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/docs/) is a 1993–94 collection. Three method-bearing documents were read directly:

- [`fast-random-nums.txt`](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/docs/fast-random-nums.txt) describes the r250 XOR recurrence and a 607-word Tausworthe example. A later correction in the same file limits the stated period claim. The puzzle database has at most 135 indexed tiers and only 83 known keys, so a one-word-per-key lag-250 or lag-607 recurrence has **zero directly testable equations**.
- [`shift-register-cipher.txt`](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/docs/shift-register-cipher.txt) gives a 55-word lagged-addition generator with pointers at 55 and 24 and mentions 73-, 87-, 97-, and 98-word variants. Translating pointer direction gives lags 55/24; both 24 and complementary 31 were tested to protect against an indexing convention error. Complementary lags were also tested for the listed variants.
- [`shuffle-array.txt`](https://ftp.funet.fi/pub/mirrors/idea.sec.dsi.unimi.it/rpub.cl.msu.edu/crypt/docs/shuffle-array.txt) shows how an incorrect swap scheme biases permutations relative to Fisher–Yates. This could matter only if the creator shuffled a known set or the key-ordering operation is identified. It does not supply a scalar relation from the current data.

## Exact recurrence check

Run `python3 -m research.analysis.archive_rng_recurrence_check_20261020`. The script tests each equation only when the current tier and both predecessor tiers have known private keys. It compares the low 8, 16, 32, and 64 bits modulo word width. The raw tier list and first mismatches are in `archive_rng_recurrence_check_20261020.json`.

| Lag pair | 32-bit matches / equations |
|---|---:|
| 55, 24 | 0 / 19 |
| 55, 31 | 0 / 21 |
| 73, 31 | 0 / 6 |
| 73, 42 | 0 / 8 |
| 87, 74 | 0 / 10 |
| 97, 33 | 0 / 1 |
| 97, 64 | 0 / 7 |
| 98, 71 | 0 / 8 |
| r250: 250, 103 or 147 | 0 / 0 (not testable) |

The check rejects the **direct one-output-word-per-puzzle-key** lagged-addition model wherever equations exist. It does not reject generators used with multiple 32-bit draws per wallet key, hashing, whitening, skipped outputs, or a different key ordering. The known masking claim supports testing preserved low bits, but the exact pre-mask wallet process is not known.

## Next discriminating method

Determine the wallet's draw count and byte order, or identify a specific pre-2015 wallet RNG implementation. Then flatten the observed low-bit fragments at the correct stride and backtest its recurrence against solved tiers before treating it as an unknown-key predictor.
