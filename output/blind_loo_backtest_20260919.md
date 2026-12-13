# Blind LOO backtest of the C-Theory pipeline (2026-09-19)

Every calibration set excludes the target key (leave-one-out).
The Δ2 tier requires an **exact** value match: one wrong Δ2 gives a
wrong R1 and the D1 kangaroo on that slot finds nothing.

| Metric | Keys ≥ 105 (7) |
|--------|------|
| R2 in tier jobs | 7/7 |
| C2 in search order | 7/7 |
| Δ2 in BLIND top-16 hints | 0/7 |
| Δ2 anywhere in blind hints | 0/7 |
| Δ2 in LEAKY top-16 (old harness) | 7/7 |
| C1 in search order | 7/7 |
| Blind full slot (R2∧C2∧Δ2∧C1) | 0/7 |

## Per-key

| N | R2 rank | C2 | Δ2 blind rank | Δ2 leaky rank | C1 | D1 ratio | D1 center dist |
|---|---------|----|---------------|---------------|----|----------|----------------|
| 105 | 15 | 2 | None | 5 | 1 | 0.395548 | 0.002581 (ratio_N110) |
| 110 | 158 | 1 | None | 5 | 0 | 0.392967 | 0.002581 (ratio_N105) |
| 115 | 34 | 0 | None | 6 | 0 | 0.3167 | 0.001673 (ratio_N120) |
| 120 | 279 | 2 | None | 7 | 1 | 0.318373 | 0.001673 (ratio_N115) |
| 125 | 458 | 0 | None | 8 | 0 | 0.774441 | 0.078531 (ratio_N130) |
| 130 | 40 | 0 | None | 9 | 2 | 0.69591 | 0.078531 (ratio_N125) |
| 135 | 258 | 0 | None | 10 | 0 | 0.981692 | 0.207251 (ratio_N125) |
