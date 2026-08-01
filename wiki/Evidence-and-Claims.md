# Evidence and claims

This repository publishes research claims, and several of them conflict with each
other depending on which branch you read. This page records what is actually
established, what is heuristic, and what has been retracted — so nobody quotes a
number that was withdrawn on a branch that never merged.

## The tier system

`CONTRIBUTING.md` requires every empirical claim to carry a tier:

| Tier | Meaning |
| --- | --- |
| **I** | Reproducible structural identity, verified on the 82-key corpus |
| **II** | Heuristic or metadata-guided search, not proven |
| **III** | Falsified, with a logged zero-hit scan |

and states: *"Do not promote Tier II hypotheses to Tier I without verification on
the unsolved target."*

## Claim 1 — the C-Theory speedup was retracted

**On `main`:** `papers/bitcoin_research_manuscript.md` still advertises the
minimal tier as **"~380,000× faster"** with a per-slot speedup of ~2.5×10⁶.

**Retracted on** [`Evidence-and-Claims`](Evidence-and-Claims.md)
(PR [#62](https://github.com/escache/distinguished-kangaroo/pull/62), open since
2026-07-26), in `output/PUZZLE_STATUS_NOTE.md`. The argument:

1. `k = R1³ + C1·R1² + D1` is a **tautology** — a greedy mixed-radix rewrite that
   holds for essentially any integer, verified on 1000/1000 random 134-bit values.
   "Exact on 82/82 keys" therefore carries no predictive information.
2. The `S3…S8` anchors are functions of the bit length `N` alone, and collapse to
   1 at `N = 135`.
3. A bijective decomposition cannot reduce search entropy. Splitting an interval
   into `m` per-slot kangaroos costs `√m ×` the single-interval kangaroo unless a
   real predictor discards slots.
4. The only predictor, FUSED R2, is weak (53.5% within ±1%). With ≈2^29.9 Δ2
   candidates per `(R2, C2)` for #135, a ±3% window spans ≈2^43.9 slots, giving
   honest expected work ≈**2^91** — worse than a plain interval kangaroo at ≈2^68.

The branch adds "Superseded" pointers to `papers/bitcoin_research_manuscript.md`
§4.16 and `output/ctheory_puzzle135.md`. **Because the branch is unmerged, `main`
carries the superseded text without the pointer.** Treat the speedup claim as
withdrawn.

**What survives the retraction**, per the same note: PWSK
(`kangaroo_solver/pwsk.py`, correct and degrading to uniform kangaroo on a flat
prior), the weak-entropy scanners (a real recovery vector), the BEC audit
envelope, and the unusually complete falsification log.

## Claim 2 — puzzle #135 has a verified private key on an unmerged branch

[`cursor/puzzle135-solution-c7e2`](Branch-cursor-puzzle135-solution-c7e2.md)
(PR [#76](https://github.com/escache/distinguished-kangaroo/pull/76), draft)
records a private key for puzzle #135, marks it solved in
`data/puzzle_targets.csv`, and bumps the corpus from 82 to 83 keys.

The key checks out. Running the repository's own secp256k1 code against the key
in that PR reproduces the on-chain public key exactly:

```
in range [2^134, 2^135): True
derived pub: 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
target  pub: 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
match: True
```

Two caveats that matter more than the arithmetic:

* **Provenance.** The PR describes the key as "provided in this session" — it was
  supplied to the agent, not produced by this repository's pipeline. Nothing in
  the branch demonstrates that C-Theory, the GPU export, or any hunt found it.
* **It falsifies the leading hypotheses.** The actual `R2` is **32,207**, against
  a FUSED prediction of **31,341.5** (off by 865.5, outside the ±1% window that
  the minimal tier bets on) and against the TRAILING chain's **32,003**. The
  branch confirms `TRAILING_138` is not `k135`.

`main` still lists #135 as unsolved in `data/puzzle_targets.csv`. `README.md`
now matches that status and points at the draft branch rather than claiming a
landed solve. Anything derived downstream — such as the
[#140 calibration branch](Branch-cursor-ctheory-puzzle140-math-7f0b.md), which
treats k135 as known — inherits this dependency.

## Claim 3 — there is no key-generation shortcut

Consistently supported across several independent branches and the manuscript's
falsification log.

From `output/PUZZLE_STATUS_NOTE.md` (PR #62), tested against the 82 solved keys
with held-out validation, all failed: per-position and per-nibble XOR transitions,
sliding-window shared bit runs, LFSR with Berlekamp–Massey, 2-adic recurrences,
consecutive-difference factoring, BIP32 leveled derivation, iterated hashing, and
3-term arithmetic progressions.

From [`cursor/ctheory-puzzle140-math-7f0b`](Branch-cursor-ctheory-puzzle140-math-7f0b.md)
(PR #77), across five fresh analyses:

* No shared unmasked seed: 0 prefix hits, 0 suffix hits at N≥15; maximum shared
  leading bits 11 versus a random-key control mean of 12.3; consecutive-key bit
  agreement 0.506.
* Deeper decomposition cannot help: entropy is conserved, and the "deep-digit
  skew" that motivated it appears identically on random integers.
* The full 83-key slot backtest finds every coordinate consistent with i.i.d.
  uniform, and identifies the pipeline's old "100% oracle Δ2" result as
  **in-sample leakage**.

From [`Kangaroo-and-C-Theory`](Kangaroo-and-C-Theory.md)
(PR #61), after 22 commits of generator hunting: consecutive puzzle keys behave as
n-bit random residuals, a sparse MSB+mid step cannot generate them, and the #70
low-6-bit fingerprint that started the search is chance.

From [`cursor/bitsavers-ctheory-agent-bbc6`](Branch-cursor-bitsavers-ctheory-agent-bbc6.md)
(PR #78), searching the literature for the same structure: no identical published
structure exists; the closest analogues (Horner form, balanced ternary, hybrid
binary-ternary) are syntactic rather than mathematical.

The one avenue not closed by cross-key analysis is a **weak generator** — a small
PRNG seed behind the key generation process. That is a hypothesis about the
generator, not about the key values, and it is what the
[weak-entropy workstream](Weak-Entropy-Research.md) exists to test.

## Claim 4 — the GPU cost model was measured, not guessed

**On `main`:** `kangaroo_solver/gpu_cost.py` throughput figures originate from the
RCKangaroo README, scaled by a `PLAYBOOK_COMPLETION_FACTOR` of 2.5.

**Corrected on** [`devin/1785329195-gpu-benchmark`](Branch-devin-1785329195-gpu-benchmark.md)
(PR [#71](https://github.com/escache/distinguished-kangaroo/pull/71), open,
non-draft), which adds an actual benchmark harness and finds the hardcoded rates
wrong in both directions. RCKangaroo v4 ships turbo assembly kernels only for
compute capability 8.9 and 12.0, so an RTX 4090 does ~14.5 GKeys/s where the model
assumed 3.0, while an A100 falls back to the generic CUDA path at ~5.0. The
practical conclusion is inverted from the playbook: datacenter cards are *slower
per card* than a 4090 while costing more, and the focus tier drops from
"~$1,400 / 21 days" to roughly $200 / 12 days on one 4090.

The measurement was made on an A100 pod (5.15 GKeys/s across two GPUs). Until this
lands, every wall-time and dollar figure in `vultr/GPU_PLAYBOOK.md` and the
manuscript should be read as an estimate from unverified constants.

## Claim 5 — no classical `o(√W)` kangaroo shortcut exists

`papers/snapshots/sqrt_w_shortcuts.md` on
[`cursor/ctheory-unified-hunt-runbook-99c6`](Branch-cursor-ctheory-unified-hunt-runbook-99c6.md)
surveys arXiv and IACR ePrint for interval-DLP shortcuts. Published constants:
about `1.71√W` for multi-kangaroo and about `1.36√W` in theory for Gaudry–Schost
with negation, against this repo's measured `2.08√W`. That is a constant-factor
gap of at most ~1.5×, not an asymptotic break. No classical `o(√W)` result was
found.

## Tier III — falsified, do not retry

From `papers/CTHEORY_CHEATSHEET.md`:

* Blind universal `D1/R1²` and `Δ2/R2²` ratio heuristics (0.02–1.0 spread)
* Wrapped CT at N≥105 with W=7
* `puzzle_bounded_d1` at N≥67
* Remainder `R0`/ε sub-kangaroo versus full D1
* `LOW71±24b` as `k71` (16.8M miss)
* TRAILING, `rest106`, and DP distances used as keys
* Orbit score 9 → address (0 of 1800)
* Nonce reuse across 51 early-coinbase signatures

## Reading order if you only trust one thing

1. `output/PUZZLE_STATUS_NOTE.md` on the research-console branch — the most
   honest per-target summary in the repository.
2. `papers/CTHEORY_CHEATSHEET.md` on `main` — the Tier III list.
3. This page, for what changed since either was written.
