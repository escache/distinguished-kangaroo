# Glossary

Terms you need to read the crypto workstream. AgentFlow vocabulary is defined on
the [AgentFlow](AgentFlow.md) page.

## Bitcoin puzzle basics

**Puzzle #N** — one of 160 addresses funded in 2015 whose private key lies in
`[2^(N-1), 2^N - 1]`. `data/puzzle_targets.csv` holds all 160 rows; 82 have a
known private key and form the corpus every backtest in this repo uses. A puzzle
is *kangaroo-eligible* only if its public key is on-chain (it appears once the
address has spent), which is true for #135, #140, #145, #150, #155 and #160
among the unsolved ones. Address-only targets such as #71 cannot be attacked
with kangaroo at all.

**Block 1 coinbase key `w`** — a separate ECDLP target built from the manually
generated nonces in early coinbase spends. Constants live in
`kangaroo_solver/block1.py`.

## Pollard kangaroo

**Distinguished point (DP)** — a point on a pseudorandom walk whose x-coordinate
matches a cheap predicate (a fixed prefix of zero bits). Only DPs are stored, which
is what makes the collision search fit in memory. `kangaroo_solver/dp_parser.py`
parses the binary dump in `data/original_binary_input.txt`.

**Tame and wild herds** — tame walks start from known scalars inside the target
range; wild walks start from the unknown target point `Q`. When a tame and a wild
walk land on the same DP the private key falls out of
`d = k_tame + dist_tame - dist_wild`. Implemented in `kangaroo_solver/collision.py`
and `kangaroo_solver/phase.py`.

**√W law** — the expected work to solve an interval of width `W` is proportional
to `√W`. This repo's herd measures about `2.08√W`; the literature survey on the
[unified hunt PR #79](https://github.com/escache/distinguished-kangaroo/pull/79) puts
the best published constants near `1.71√W` (multi-kangaroo) and `1.36√W`
(Gaudry–Schost with negation). No classical `o(√W)` method is known.

**RCKangaroo / PSCKangaroo** — third-party CUDA kangaroo solvers this repo builds
and drives. See [GPU deployment](GPU-Deployment.md).

## C-Theory

A cubic re-encoding of a private key, defined in `kangaroo_solver/ctheory.py`.

```
k  = R1³ + C1·R1² + D1
R1 = R2³ + C2·R2² + Δ2
R2 = S3³ + γ3·S3² + δ3
S3 = S4³ + γ4·S4² + δ4
S4 = S5³ + γ5·S5² + δ5
```

**Anchor tower** — `S_L = ⌊2^((N-1)/3^L)⌋` for levels 3–8. Exact on 82/82 solved
keys for levels 4–8 and 81/82 for level 3. Level 9 (divisor `3^9 = 19683`) is
declared pending because no solved puzzle is large enough to test it.

**`VERIFIED`** — a 13-row table in `ctheory.py` recording `(N, R1, C1, R2, C2, S3)`
for solved puzzles 67 through 130. It is reference data for the predictors, not a
proof of anything by itself.

**FUSED R2** — the mean of four R2 predictors (gap-5, gap-15, linear regression,
and a P/N-weighted estimate). For #135 it predicts `R2 ≈ 31,341`. Leave-one-out
hit rates over N=40–130 are 53.5% within ±1%, 67.4% within ±3%, 83.7% within ±5%.

**TRAILING / `TRAILING_138`** — the constant
`0x677C41C59A37363851BBA21A2DB1A8EB95`, extracted from post-x metadata in the DP
dump. It lands inside the #135 range, which is why it was investigated, but
`verify_private_key` rejects it against the #135 pubkey. It is a Tier II probe
(it implies `R2 = 32,003`), never a key.

**Δ2 / Phase 2** — searching `Δ2 ∈ [0, R2²)` so that the resulting `R1` is
feasible for the puzzle range. `kangaroo_solver/phase2.py` computes the feasible
interval; `research.py` supplies strategic hints so N≥130 does not require a full
`R2²` scan.

**D1 / Phase 3** — the final kangaroo over `D1 ∈ [0, R1²)` against the target
point. `phase3_mode()` returns `d1` for N≥130, meaning roughly `2^47` operations
per exported slot for #135.

**Wrapped CT** — an alternative Phase 3 that clusters shifted D1 wraps into a
multi-target kangaroo. Falsified for N≥105 at W=7 because the wrap span is tiny
next to `R1²`; retained only for lower tiers.

**Slot** — one exported search unit: a concrete `(R2, C2, Δ2, C1)` branch plus a
D1 interval, written as a solver config by `export_ctheory_gpu_d1.py`. Tiers
(`minimal`, `focus`, `quick`, `normal`, `wide`, `narrow`) select how many slots to
emit.

**BEC (Bounded ECDLP Certificate)** — the audit envelope `kangaroo_solver/bec.py`
attaches to an exported manifest so a hunt result can be tied back to the exact
search bounds it covered.

## Evidence tiers

Used throughout `papers/` and enforced by `CONTRIBUTING.md`:

| Tier | Meaning | Example |
| --- | --- | --- |
| **I** | Reproducible structural identity, verified on the corpus | `decompose_full()` round-trips 82/82 solved keys |
| **II** | Heuristic or metadata-guided, not proven | FUSED R2 windows, the TRAILING chain |
| **III** | Falsified, with a logged zero-hit scan | Wrapped CT at N≥105, TRAILING-as-key, orbit-score keys |

The rule in `CONTRIBUTING.md` is that a Tier II hypothesis may not be promoted to
Tier I without verification on an unsolved target. See
[Evidence and claims](Evidence-and-Claims.md) for where that rule was tested.

## Weak entropy

**Milk Sad (CVE-2023-39910)** — libbitcoin's `bx seed` seeded `std::mt19937` with a
32-bit clock value, collapsing the BIP39 seed space to `2^32`.

**Profanity** — an Ethereum vanity-address generator whose `mt19937_64` seed
expansion is similarly 32-bit bounded.

**Randstorm** — pre-2014 BitcoinJS wallets seeded from a weak browser
`Math.random()` (`v8_mwc1616` in the family registry).

**Family** — an entry in `weak_entropy_families.py` mapping a named PRNG to a
keystream model, so one scanner can sweep many vulnerability classes. Each family
has Python and CUDA implementations that `tests/test_weak_entropy_cuda_port.py`
asserts are byte-identical.

**hash160 index** — a sorted/Bloom-filtered index of funded-address hashes
(`build_loyce_index.py`) that GPU scanners test candidate keys against.
