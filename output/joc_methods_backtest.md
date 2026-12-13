# JoC methods corpus backtest

Keys tested: N≥105 (7 puzzles). Hunt tier=focus, D₁ preset=high_n_minmax.

## Method summary (full corpus)

| Method | Tier | Applicable | Success % | JoC reference |
|--------|------|------------|-----------|---------------|
| `interval_dlog` | I | yes | 71.4% | Pollard, J. Cryptol. 13(4), 2000; Galbraith–Pollard–Ruprai, … |
| `csp_slot` | I | yes | 57.1% | CSP layer (ctheory_csp.py); interval DLog via phase2/d1_narr… |
| `hunt_pipeline` | II | yes | 0.0% | research.py planner; FUSED R₂ / Δ₂ hints |
| `ddl_bounds` | III | no | n/a | Dinur–Keller–Klein, J. Cryptol. 33(3), 2020 (ePrint 2018/731… |
| `ec_hnp_synthetic` | III | no | n/a | Xu–Sarkar–Wang–Hu, J. Cryptol. 39(2), 2026 (ePrint 2022/1239… |
| `cover_attack` | II | no | n/a | Song Tian, J. Cryptol. 36(4), 2023; genus-3 isogeny, J. Cryp… |
| `extension_field_ic` | II | no | n/a | Gaudry–Diem; Vitse–Vitse, J. Cryptol. (extension fields) |
| `genus_isogeny` | II | no | n/a | Galbraith–Petit–Silva, J. Cryptol. 33(1), 2020; Song Tian 34… |

## By puzzle band

| Band | Keys | interval_dlog | csp_slot | hunt_pipeline | Tier I roundtrip |
|------|------|---------------|----------|---------------|------------------|
| all | 7 | 71.4% | 57.1% | 0.0% | 100.0% |
| N_ge_67 | 7 | 71.4% | 57.1% | 0.0% | 100.0% |
| N_ge_75 | 7 | 71.4% | 57.1% | 0.0% | 100.0% |
| N_ge_105 | 7 | 71.4% | 57.1% | 0.0% | 100.0% |
| N_105_130 | 6 | 83.3% | 50.0% | 0.0% | 100.0% |

## Re-encoding audit (corpus)

- Keys: 7
- Δ₂ entropy grows: 71.4%
- D₁ entropy grows: 71.4%
- Conclusion: Re-encoding is bijective on every key; sub-digit blind fanout ≥ parent remainder range (strictly larger for hunt-scale remainders).

## EC-HNP synthetic (known-key oracle only)

- Mean MSB bits to tractable kangaroo: 43.0
- Note: Synthetic oracle on known keys; not available pubkey-only.

## Reproducible commands

```bash
python3 research/ctheory/backtest_joc_methods.py
python3 research/ctheory/backtest_joc_methods.py --min-n 105  # high-N only
python3 -m pytest tests/test_joc_methods.py -q
python3 research/ctheory/backtest_csp_orderings.py --min-n 105
python3 backtest_hunt_pipeline.py
```

Pipeline hook: `evaluate_hunt_slot()` in `kangaroo_solver.joc_methods`.