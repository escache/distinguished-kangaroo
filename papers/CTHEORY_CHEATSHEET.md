# C-Theory cheat sheet

Quick reference for `papers/bitcoin_research_manuscript.md`. Full detail in Appendices A–H.

## Core identity (Tier I)

```
k = R₁³ + C₁·R₁² + D₁
R₁ = R₂³ + C₂·R₂² + Δ₂
S₃ = ⌊2^((N−1)/27)⌋   (81/82 exact)
S₆ = ⌊2^((N−1)/729)⌋  (82/82 exact)
S₇ = ⌊2^((N−1)/2187)⌋ (82/82 exact)
S₈ = ⌊2^((N−1)/6561)⌋ (82/82 exact)
```

Recurses through S₄, S₅ with (γ, δ) bands. `decompose_full(k)` exact on **82/82** solved keys.

## Phase pipeline (#135)

| Phase | Work | Output |
|-------|------|--------|
| 0 | S₃, S₄, S₅ anchors | deterministic |
| 1 | FUSED R₂ window | ±3–5% (not ±1%) |
| 2 | Feasible R₁, Δ₂ hints | ~59M ops |
| 3 | D1 kangaroo per slot | ~2^47 ops/slot |

**Mode:** `d1_kangaroo` for N≥105. Wrapped CT **falsified** at W=7 for high-N.

## #135 targets (unsolved)

| Hint | Value |
|------|-------|
| FUSED R₂ | 31,342 |
| TRAILING R₂ | 32,003 (+2.1% vs FUSED) — **Tier II metadata, not verified k135** |
| TRAILING Δ₂ | 55,703,163 |
| TRAILING R₁ | 32,777,272,567,190 (45 bits) |
| Pubkey | `02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16` |

## Cost snapshot (4× RTX 4090)

| Tier | Slots | Wall | Cost |
|------|-------|------|------|
| minimal (FUSED rank #1) | 1 | ~4–16 hr* | ~$11–44 |
| **narrow** (two_phase, C₁=2) | 96 | ~16 hr | ~$1k |
| aggressive (FUSED±1% only) | 96 | ~16 hr | ~$1k |
| lattice (full 2429 R₂ ranked) | cap with `--max-slots` | varies | use only if narrow misses |
| focus | 99 | ~16 days | ~$1k |

\*Optimistic model ~$11/4h; conservative 2.5× safety → ~$44/16h.

## LOO hit rates (FUSED R₂, N=40–130)

| Window | Hit rate |
|--------|----------|
| ±1% | 53.5% |
| ±3% | 67.4% |
| ±5% | 83.7% |

## Disproved — do not retry (Tier III)

- D1/R₁², Δ₂/R₂² ratio heuristics
- Wrapped CT at N≥105, W=7
- LOW71±24b as k₇₁ (16.8M miss)
- TRAILING / rest106 / DP distances as keys
- Orbit score 9 → address (0/1800)
- Nonce reuse in 51 early-coinbase sigs

## Key commands

```bash
python3 backtest_deeper_decomposition.py
python3 export_p135_r2_ranked.py
python3 export_ctheory_gpu_d1.py --tier minimal   # FUSED-nearest R₂
python3 analyze_search_narrowing.py
python3 export_ctheory_gpu_d1.py --tier narrow --max-slots 96
python3 analyze_ctheory_puzzle135.py --self-test
python3 scripts/validate_ctheory_math.py
python3 export_ctheory_gpu_d1.py --tier minimal
python3 scripts/plot_ctheory_figures.py
python3 -m pytest -q
```

## Status (July 2026)

**UNSOLVED:** #135, #71, Block 1 w
