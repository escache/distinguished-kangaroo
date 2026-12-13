# C-Theory cheat sheet

> **Retraction:** The ~380,000× C-Theory speedup claim is **withdrawn**. Honest
> expected work for #135 slot fanout is ≈**2^91** ops — worse than plain kangaroo
> (≈2^68). See [`output/PUZZLE_STATUS_NOTE.md`](../output/PUZZLE_STATUS_NOTE.md).
> §4.16 of the manuscript retains superseded tables for audit history only.

Quick reference for `papers/bitcoin_research_manuscript.md`. Full detail in Appendices A–H.

## Core identity (Tier I)

```
k = R₁³ + C₁·R₁² + D₁
R₁ = R₂³ + C₂·R₂² + Δ₂
S₃ = ⌊2^((N−1)/27)⌋   (81/82 exact)
S₄..S₈ = ⌊2^((N−1)/3^L)⌋ (82/82 exact)
```

Recurses through (γ, δ) bands. `decompose_full(k)` exact on **82/82** solved keys. At #135: S₃=31, S₄=3, S₅..S₈=1 (no extra freedom).

## Phase pipeline (#135)

| Phase | Work | Output |
|-------|------|--------|
| 0 | S₃–S₈ anchors | deterministic |
| 1 | FUSED R₂ window / **two_phase narrow** | 2,429 → **1,195** R₂ (51% cut) |
| 2 | Feasible R₁, Δ₂ hints | ~59M ops |
| 3 | D1 kangaroo per slot | ~2^47 ops/slot (or ~2^45.3 narrowed) |

**Mode:** `d1_kangaroo` for N≥105. Wrapped CT **falsified** at W=7 for high-N.

## #135 targets (unsolved)

| Hint | Value |
|------|-------|
| FUSED R₂ (rank #1) | **31,341** |
| TRAILING R₂ | 32,003 (+2.1% vs FUSED) — **Tier II metadata, rank ~1,324** |
| Feasible R₂ lattice | 2,429 values (S₃=31 fixed) |
| TRAILING Δ₂ | 55,703,163 |
| Pubkey | `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16` |

## Search narrowing (July 2026)

| Layer | Preset | Cut | LOO |
|-------|--------|-----|-----|
| R₂ | `two_phase` | 51% (→96 GPU slots) | 6/12 (N≥75) |
| D₁ | `high_n_minmax` | **54% width** | 4/6 (#105–130) |
| D₁ | `two_phase_high_n` | 54% + complement | 6/6 union |

D₁ band: `D₁/R₁² ∈ [0.3167, 0.7744]` from solved #105–#130.

## Throughput snapshot (external RTX 4090; Vultr does not sell it)

| Tier | Slots | Wall | Cost |
|------|-------|------|------|
| minimal (FUSED rank #1) | 1 | ~1.3–3.4 hr* | provider price required |
| **narrow** (two_phase R₂, C₁=2) | 96 | ~14 days | provider price required |
| + `high_n_minmax` D₁ | same | ~same | ~32% less ops/slot if band hits |
| lattice (2429 R₂ ranked) | cap | varies | if narrow misses |

\*Raw export model uses 8 GKeys/s; conservative 2.5× safety changes wall time
from ~1.3h to ~3.4h. Throughput is from the
[RCKangaroo README](https://raw.githubusercontent.com/RetiredC/RCKangaroo/main/README.md).
No Vultr price applies because Vultr does not sell an RTX 4090.

## LOO hit rates (FUSED R₂, N=40–130)

| Window | Hit rate |
|--------|----------|
| ±1% | 53.5% |
| ±3% | 67.4% |
| ±5% | 83.7% |

## Arithmetic, not evidence (see `ctheory_arithmetic.tex`)

These Tier I "laws" hold for **any** integer and carry no information about key
generation. Uniform random keys score the same on all of them.

| Claim | Why it cannot fail |
|-------|--------------------|
| Round-trip 82/82 | Division algorithm — the tower is a mixed-radix numeral system |
| `D₁ < R₁²`, `Δ₂ < R₂²` | True by construction (remainder of a division) |
| `C₁,C₂ ∈ {0,1,2}` at N≥67 | `C ≤ 3` for any `R ≥ 4`; expected exceptions on the corpus: 0.03 |
| `S₄..S₈` exact 82/82 | Those anchors are constants of the whole tier |
| `S₃` miss at N=63 | Forced: `5²⁷ ∈ [2⁶², 2⁶³)` breaks the top 38.4% of the tier |
| Feasible R₂ lattice = 2,429 | Equals `[⌊2^(134/9)⌋, ⌊(2¹³⁵−1)^(1/9)⌋]` — no pruning from anchors |

**Slot budget (N=135):** exhausting the tower costs ≥ 2^90.1 ops vs 2^68.1 for a
plain full-interval kangaroo. A hunt must supply **22.3 bits** of correct prior
about R₁ to break even; that is also the maximum possible speedup. The 96-slot
`narrow` tier asserts 38.1 bits, of which ≤11.3 can come from R₂.

## Disproved — do not retry (Tier III)

- **Blind universal** D₁/R₁², Δ₂/R₂² ratio heuristics (0.02–1.0 spread)
- Wrapped CT at N≥105, W=7
- `puzzle_bounded_d1` at N≥67
- Remainder R₀/ε sub-kangaroo vs full D₁
- LOW71±24b as k₇₁ (16.8M miss)
- TRAILING / rest106 / DP distances as keys
- Orbit score 9 → address (0/1800)
- Nonce reuse in 51 early-coinbase sigs

## Contract-driven hunt (Rust base → CUDA modules → package)

1. **BASE** `rust/kangaroo_fast` (~40–50×) — required herd engine  
2. **MODULE** ports in `kangaroo_solver/runtime/`  
3. **CUDA** stubs in `cuda/ctheory_modules/<id>/`  
4. **PKG** `packages/ctheory-kangaroo` via `bash packages/build_ctheory_kangaroo_package.sh`

```bash
python3 scripts/ctheory_runtime_status.py --require-rust
python3 scripts/compose_gpu_hunt_stack.py --tier narrow --d1-preset two_phase_high_n
python3 -m agentflow runbook --name ctheory_unified_hunt --goal "p135 rust-base hunt"
```

## Key commands

```bash
python3 backtest_deeper_decomposition.py
python3 analyze_search_narrowing.py
python3 analyze_d1_narrowing.py
python3 export_p135_r2_ranked.py
python3 scripts/compose_gpu_hunt_stack.py --tier minimal --d1-preset high_n_minmax
python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset two_phase_high_n --d1-phase 1
python3 analyze_ctheory_puzzle135.py --self-test
python3 scripts/validate_ctheory_math.py
python3 scripts/verify_ctheory_theorems.py
python3 -m pytest -q
```
