# Half-generator hypothesis: all-known-key backtest

Run `python3 -m research.analysis.half_generator_known_keys_backtest_20261020` from the project root. The machine-readable result is `output/half_generator_known_keys_backtest_20261020.json`. The script uses all 83 solved keys in `data/puzzle_targets.csv` (tiers 1–135), OpenSSL domain parameters, and `cryptography` secp256k1 public-key multiplication.

## Exact checks

For every solved key `k`, the computed `kG` matches its recorded compressed public key. The script independently computes `Q/2 = (k(n+1)/2 mod n)G` and checks `2(Q/2)=Q` with affine point addition. All 83 pass. Thus using `H=G/2`, the same target is `Q=(2k)H`; this relation is exact and known, but it does not determine `k`.

## Coordinate-pattern backtest

Six metrics were specified: mean count of matching leading and trailing hex digits between the x-coordinate of `H` and either `Q` or `Q/2`, plus the fraction whose first cubic coefficient of the x-coordinate is zero. For each of 1,000 control sets (seed 20261020), one key is drawn uniformly from each matching puzzle interval and all six metrics are recomputed. The reported p-value replays selection of the largest absolute standardized difference over all six metrics.

| Metric | Solved keys | Matched control mean | z |
|---|---:|---:|---:|
| x(Q) leading digits | 0.0843 | 0.0623 | 0.778 |
| x(Q) trailing digits | 0.0964 | 0.0670 | 0.999 |
| x(Q/2) leading digits | 0.8193 | 0.8333 | -0.505 |
| x(Q/2) trailing digits | 0.8554 | 0.8428 | 0.431 |
| cubic c1(x(Q)) = 0 | 0.3253 | 0.3195 | 0.112 |
| cubic c1(x(Q/2)) = 0 | 0.3614 | 0.3369 | 0.476 |

The largest `|z|` is 0.999; empirical familywise p is 0.9051. These data show no coordinate beacon under the tested family. The unusual 224/256 half-generator coordinate equality remains a fact about the *fixed generators*. It does not transfer to the puzzle targets when multiplied by their unknown scalars.

## Scope

This is an empirical backtest of these six metrics, not a proof against all creator-specific constructions. The 83 solved keys include low tiers, so the control matches every tier's actual interval rather than assuming all points have uniformly distributed x-coordinates. No unsolved interval was narrowed.
