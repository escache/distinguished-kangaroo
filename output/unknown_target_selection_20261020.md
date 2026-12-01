# Unknown-puzzle parameter inventory and target choice

**Scope.** The local corpus has 160 puzzles, 83 recorded solved keys, and 77 unknowns. Each of the 77 unknowns was inventoried for address, HASH160, public key, exact key interval, generic search exponent, cubic anchors `R1,R2,S3..S9`, and complete possible coefficient sets `g1..g9`. The complete rows are in `unknown_parameter_inventory_20261020.csv` and `.json`. All unknown addresses passed Base58Check and matched the stored HASH160; all five recorded public keys hashed to their target HASH160. Exact endpoint/interval logic was checked against 7,854 endpoint and random decompositions across the 77 rows.

## What the parameters show

| Parameter fact | Unknown targets affected | Predictive meaning |
|---|---:|---|
| Public key recorded | 5: #140, #145, #150, #155, #160 | A target-point interval discrete-log method is applicable |
| Address only | 72, starting #71 | Candidate private keys can be checked through HASH160; target-point interval methods lack the point |
| `S5..S9=1` | 77 of 77 | Forced by each tier's bit range; no narrowing |
| `g5` fixed | 76 of 77 | Usually forced by the tier's small `S4`; no narrowing when fixed |
| `g4` fixed | 69 of 77 | Forced by the tier in those cases; no narrowing |
| `g3` fixed | 7 of 77 | Forced by the tier in those cases; no narrowing |

The coefficient sets were computed over the *entire allowed interval*, including resets at cube boundaries. A fixed coefficient provides zero information about the key conditional on the advertised tier. Variable coefficients are unknown until a key or a separately justified generator model determines them.

## Most promising targets under current evidence

| Target | Known data | Full interval width | Generic work scale | Index-derived facts | Current prediction |
|---|---|---:|---:|---|---|
| #71 | Address only | `2^70` keys | `2^70` candidate key/address checks | `R2=219..237`, `S3=6`, `g3=0`, `g4=5` | None validated |
| #140 | Public key verified against target HASH160 | `2^139` keys | order `2^69.5` group operations by interval kangaroo, before constants | `R2=44590..48160`, `S3=35..36`, `g4=0 or 1`, `g5=2` | None validated |

All other address-only unknowns have wider intervals than #71. All other known-public-key unknowns have wider intervals than #140. Thus **#140 is the best target for a public-point search or target-specific cryptographic test**, while **#71 is the best address-only target for testing an independently specified generator prediction**. Neither choice supplies a viable key prediction by itself.

The historical gap-5 `R2` rule does not materially narrow either target. Since `R2(k)=floor(k^(1/9))`, an integer `R2` window `[L,H]` corresponds exactly to `[L^9,(H+1)^9-1]` intersected with the puzzle interval. A predeclared ±2% `R2` window covers 46.04% of #71's scalar interval and 49.28% of #140's. In a retrospective forward check on nine solved tiers #95–#135, it hit 5 keys versus 3.94 expected from the windows' exact scalar coverage under uniform sampling (descriptive tail 0.345). That rule was examined during earlier exploratory research, so this is not a fresh prospective significance result. See `r2_window_target_audit_20261020.json`.

The older `PUZZLE_STATUS_NOTE.md` describes #140 focus-tier slots as an operational GPU route. The later October structural audit reports that 96 exported D1 intervals covered 0 of 7 held-out solved keys and only `1.634 × 10^-12` of #140's interval under a uniform baseline. The slot plan therefore cannot be treated as a validated full-target strategy.

**Decision.** Focus the next *prediction* experiment on a concrete generator model that outputs candidate keys for held-out solved tiers and then #140/#71. Use #140 as the primary *target* only after that model establishes coverage; its public point permits direct verification. Do not launch a restricted-slot search on the currently unvalidated coefficient or `R2` rankings. No key is predicted or recovered by this inventory.

**Next evidence source.** A [2017 BitcoinTalk post by a self-identified creator](https://bitcointalk.org/index.php?topic=1306983.msg18765941) describes consecutive deterministic-wallet keys with a leading-bit difficulty mask. The post does not specify the wallet implementation, seed format, derivation path, index origin, or exact mask operation, and authorship is a forum claim rather than cryptographic proof. The next experiment should pin down one specific implementation and schedule from primary code or stronger provenance, freeze those choices, and require exact reproduction of higher-index solved masked keys held out from model selection. A short match at early indices is insufficient. Existing bounded Armory, Electrum v1, and 20-bit seed tests failed after short prefixes; see their reports in `output/`.

Reproduce with `python3 -m research.analysis.unknown_parameter_inventory_20261020` and `python3 -m research.analysis.r2_window_target_audit_20261020` from repository root. These commands regenerate the JSON/CSV evidence without network access.
