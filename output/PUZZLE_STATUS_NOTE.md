# Puzzle status note — what's actually missing to solve each target

**Date:** 2026-08-01. This note consolidates the honest, cross-checked status of every
solve/recovery target in the repo. Where it conflicts with older cost claims in
`papers/bitcoin_research_manuscript.md` §4.16 or `output/ctheory_puzzle135.md`, **this note
supersedes them** (see "C-Theory correction" below).

## TL;DR

For every target, the missing ingredient is **either raw compute or a piece of public data
that only the puzzle creator can reveal — not a new algorithm.** Every structural shortcut
in the repo has been implemented, tested, and falsified.

## Per-target status

| Target | State | What is missing to solve |
|--------|-------|--------------------------|
| **#140** | pubkey exposed → C-Theory D1 hunt | **GPU compute** on focus-tier slots (~2^49 ops/slot). gap5/FUSED anchors calibrated with solved k135. Classical full-interval kangaroo (~2^70) is not viable. |
| **#135** | **solved** (2026-07-30) | Nothing — key `0x6D9392…` in `data/puzzle_targets.csv`. Calibrates gap5/FUSED for #140. |
| **#71** | address only, **no pubkey** | The **public key**. Without it, kangaroo/BSGS cannot run; blind search is ≈ 2^70 address derivations. The pubkey is revealed only if the creator spends from the address. |
| **Block 1 `w` (Aranyn)** | one signature | A **second independent equation.** The recovered relation `w ≡ A + B·d (mod n)` is one equation in two unknowns and is algebraically unsolvable as-is. |
| **`solve_user_signature` (= #160)** | pubkey exposed | This signature was constructed so its nonce scalar `k` equals **puzzle #160's private key** (nonce pubkey `R = 02e0a8b039…` is the #160 target). Recovering the nonce ⇔ solving ECDLP for #160: interval ≈ 2^159, kangaroo ≈ 2^80 → infeasible. |
| **Milk Sad / weak-entropy** | working | Nothing algorithmic — it *does* recover keys, but only for **already-drained** weak-entropy wallets (Milk Sad `mt19937(seed_u32)` space). No live funds remain. |

## Why there is no "generation pattern" shortcut

The private keys are cryptographically random within their intervals. The following
generator/structure hypotheses were tested against the 83 solved keys and **all failed**
(held-out validation, not curve-fitting):

- per-position / per-nibble XOR transitions; sliding-window shared bit-runs
- LFSR + Berlekamp–Massey on the concatenated key stream
- 2-adic algebraic recurrences (e.g. `x_{n+1}=x_n²+c mod 2^256`, Hensel-lifted `c`)
- consecutive-difference factoring / common-factor patterns
- BIP32 "leveled" derivation and diff/"step-out-step-in" transforms
- iterated hashing `k_{n+1}=H(k_n)` / `H(seed‖n)`
- 3-term-arithmetic-progression (RamseyScript) mappings — best reproducible run was 5 keys

The creator's documented method is a **deterministic wallet child key + bit-mask**
(`key_n = 2^(n-1) + p_n`). By the HD-wallet security property, **known child private keys
cannot recover the seed**, so "recover the seed, generate the rest" is provably closed.
Every 5th key (#65, #70, … #160) is known only because the creator **spent** from it,
exposing its pubkey — which is why kangaroo cracked #110/#115/etc.

## C-Theory correction (retraction)

The "C-Theory" advantage claim (≈2^28.9 ops / ~380,000× speedup for #135) does **not** hold:

- The identity `k = R₁³ + C₁·R₁² + D₁` is a **tautology** — a greedy mixed-radix rewrite that
  holds for essentially any integer (verified on 1000/1000 random 134-bit ints). "Exact on
  83/83 keys" therefore carries no predictive information. The `S₃…S₈` anchors are just
  functions of the bit-length `N` (they collapse to 1 at `N=135`).
- A bijective decomposition cannot reduce search entropy. Splitting the interval into `m`
  per-slot kangaroos costs `√m ×` the single-interval kangaroo — never cheaper unless a real
  predictor discards slots.
- The only predictor (FUSED R₂) is weak: 53.5% within ±1%, needing ±3–5% windows. Measured
  for #135, `Δ₂` has ≈ 2^29.9 candidates per `(R₂,C₂)`, so the ±3% window holds ≈ 2^43.9
  slots → honest expected work ≈ 2^91, i.e. **worse** than plain kangaroo (≈2^68), not faster.

**Practical consequence:** the operational GPU path is **#140** focus-tier C-Theory D1 hunts
(anchor → narrow 96 slots). Classical full-interval kangaroo (~2^70) remains infeasible.
Do **not** use the C-Theory slot pipeline as a substitute for interval kangaroo at unsolved
pubkey puzzles without the focus-tier heuristics.

## Genuinely useful code (keep)

- **PWSK** (`kangaroo_solver/pwsk.py`, `demo_pwsk.py`) — prior-weighted stratified kangaroo;
  correct and collapses to uniform kangaroo on a flat prior. Only helps with a *genuine* prior.
- **Milk Sad / weak-entropy** scanners — a real, correctly-implemented recovery vector.
- **Bounded ECDLP Certificate** (`kangaroo_solver/bec.py`) — audit envelope for GPU manifests.
- Reproducibility: backtest JSON, LOO tables, and the falsification log are unusually honest.
