# D1 search-window narrowing audit (#135)

Goal: shrink per-slot D1 kangaroo width by **≥50%** with honest Tier I validation.

Example slot R₁ bits: **45** (FUSED-nearest narrow export).
Full D1 width: **90** bits → kangaroo ops ≈ **2^45.82**.

## Falsified / ineffective (Tier I)

- **puzzle_bounded_d1**: narrows **0/7** keys at N≥105 (puzzle range too wide vs R₁³).
- **Wrapped CT W=7**: covers **0/7** at N≥105; min W grows to **>1.5M** by N=130 (tame setup O(W) kills large-W wrapped).
- **Remainder R₀/ε sub-kangaroo**: ε/R₀² variance ≈ D1/R₁² (mean ε ratio 0.5161) — no free narrowing.
- **GLV split on D1**: degenerate for D1 ≪ n (one half carries full D1).

## Calibrated ratio band (N=105–130 neighbors)

- `D1/R₁²` min = **0.316700** (#115)
- `D1/R₁²` max = **0.774441** (#125)
- Band width = **45.8%** of R₁² (**54.2%** reduction on example R₁)
- LOO phase-1 (hold out one of 105–130): **4/6**
- LOO two-phase union: **6/6** (100% on calibration tier)

## Preset ladder (example R₁)

| Preset | Reduction | Ops bits | LOO |
|--------|-----------|----------|-----|
| `full` | 0.0% | 2^45.82 | 16/16 |
| `puzzle_bounded` | 0.0% | 2^45.82 | 16/16 |
| `high_n_minmax` | **54.23%** | 2^45.26 | 4/6 |
| `two_phase_high_n` p1 | **54.23%** | 2^45.26 | 4/6 |
| `two_phase_high_n` p1+p2 | 0% (union) | ×1.717 full | 6/6 |

## Recommended export

```bash
# Phase 1 only (~54% narrower D1, LOO 4/6 on N=105–130)
python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset high_n_minmax

# Two-phase: run phase 1 manifest, then phase 2 complement if miss
python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset two_phase_high_n --d1-phase 1
python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset two_phase_high_n --d1-phase 2
```

### Cost sketch (96 narrow slots, 4× RTX 4090)

- Full D1: **n/a (no provider price)** (~2^47.14 ops/slot)
- Narrow phase 1: **n/a (no provider price)** (~2^45.26 ops/slot, 54% width cut)

**Honest caveat:** ratio band is Tier I calibration from six solved neighbors; #135 true D1/R₁² is unknown. Use `two_phase_high_n` for guaranteed coverage on the calibration tier at ~1.41× single-pass ops if both phases run.
