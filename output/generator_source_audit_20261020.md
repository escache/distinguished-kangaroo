# Puzzle generator provenance audit — 2026-10-20

## Question

Can currently public primary evidence identify the deterministic wallet and mask well enough to predict #71 or #140 from solved keys?

## Source hierarchy and findings

1. The [2017 post by `saatoshi_rising`](https://bitcointalk.org/index.php?topic=1306983.msg18765941) says the puzzle uses consecutive deterministic-wallet keys with a leading-bit difficulty mask. This is a direct forum statement by a self-identified creator, not authenticated source code or a cryptographic proof of authorship. The post gives no wallet name, seed, path, index origin, or precise transform.
2. The [historical transaction-builder analysis](https://raw.githubusercontent.com/lutfiEmre/bitcoin-puzzle-71-research/main/TX_BUILDER_FINGERPRINT.md) reports a 256-output scripted-looking 2015 transaction. Its signature and transaction fields constrain a possible *transaction builder*, not the separate tool that supplied the 256 source private keys. It does not identify a key generator or seed.
3. The [pre-2015 generator census](https://raw.githubusercontent.com/lutfiEmre/bitcoin-puzzle-71-research/main/GENERATOR_CENSUS_PRE2015.md) lists multiple feasible deterministic families, including Casascius bulk, Electrum v1, Armory, BIP32, and custom indexed hashes; none has a documented puzzle-specific link. Its [source-sequence reassessment](https://raw.githubusercontent.com/lutfiEmre/bitcoin-puzzle-71-research/main/SOURCE_SEQUENCE_REASSESSMENT.md) correctly keeps the exact transform `T` and index mapping open. A claim that Electrum is "almost certainly" the source is not supported by this evidence.
4. Local bounded tests already cover candidate roots or seeds for Armory, Electrum v1, BIP32 path families, and small-seed generators (`output/armory_mask_report.json`, `output/electrum_v1_mask_report.json`, `output/coinvault_bip32_oracle.md`, `output/entropy_prefix_32byte_20bit_report.json`). Their short early matches fail at higher known indices. They do not exhaust random full-width seeds or all transforms.

## Mathematical limit of the present data

Under the *hypothesized* exact mask `P_n = 2^(n-1) + (K_n mod 2^(n-1))`, one solved puzzle value reveals the low `n-1` bits of its source key `K_n`. For any `n<=160`, that leaves `257-n` bits of a 256-bit `K_n` unspecified before linking outputs through a particular generator. For example, a solved #135 key leaves 122 source-key bits unspecified. The cubic coefficients are functions of `P_n` and add no independent equations. Knowing many masked outputs could constrain a **specified** seed model, but without its generator, index mapping, and transform, there is no unique next-output rule to compute.

## Route disposition

The current source-identification route is **open, awaiting new primary evidence**: a creator-linked wallet backup or root/xpub, attributable historical generator or mask source code, an authenticated second technical statement, or a dated artifact tying a concrete generator and seed material to puzzle outputs. The [independent reopening criteria](https://raw.githubusercontent.com/lutfiEmre/bitcoin-puzzle-71-research/main/REOPEN_GATE.md) identify the same categories. A new claim should be tested first against exact higher-index solved masked keys; only then against #71/#140 target data.

No presently reviewed artifact supplies that link. This is a bounded evidence audit, not proof that the source seed is unrecoverable or that the keys have full entropy. It does not justify another arbitrary seed grind or a restricted #140 kangaroo search.
