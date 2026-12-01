# Held-out cubic-remainder prediction test

**Question.** Do normalized cubic remainders across solved puzzle tiers support a simple cross-tier prediction rule beyond the structure imposed by each tier interval?

**Finite assertion tested.** Four channels were calculated as `d1/r1²`, `delta2/r2²`, `delta3/s3²`, and `delta4/s4²`. Solved tiers 67, 68, 69, 70, 75, 80, 85, 90, 95, and 100 trained two candidate rules per channel: a constant mean and a linear trend in tier number. Leave-one-out squared error on those ten tiers selected the rule, before evaluating held-out solved tiers 105, 110, 115, 120, 125, 130, and 135. The exact same fit, selection, and evaluation was replayed 2,000 times on keys sampled uniformly within each corresponding tier interval (seed 20261019).

| Remainder | Selected rule | Holdout MSE | Gain over midpoint | Controls with at least that gain |
|---|---|---:|---:|---:|
| d1 | mean | 0.08334 | -0.02124 | 65.2% |
| delta2 | mean | 0.15017 | -0.00113 | 36.1% |
| delta3 | mean | 0.12330 | +0.00237 | 23.3% |
| delta4 | mean | 0.07016 | +0.04635 | 39.2% |

No tested channel gave an unusual held-out gain against range-matched controls. The `delta4` values are coarse because S4 is only 2 or 3 at these tiers; their non-uniformity is also present in controls. The best-looking raw gain is therefore not evidence of a creator-specific pattern.

**Interpretation.** This rejects these two simple prediction rules as useful evidence on this seven-key holdout. It does not establish independence, full entropy, or the absence of a more complex generator. A future generator hypothesis needs to specify its state transition and make exact held-out masked-key predictions. Fitting more curves to these seven holdouts would contaminate the holdout; use a new externally specified model or newly solved keys for a decisive next test.

**Reproduction.** From repository root: `python3 -m research.analysis.remainder_holdout_20261019`. The run completed; results and per-tier predictions are in `remainder_holdout_20261019.json`. The source performs an exact integer decomposition and checks reconstruction for every key, including controls. Input SHA-256: CSV `d8f84ac0c35bc4f10b163ed9ee6b21538a393d943e734fdca8726d846b23b7c4`; `ctheory.py` `9b8aaa6d87ef11569180c5d4c7948434f81ddd2c053f4f224fc5a1dedefb8a20`; `puzzle_db.py` `913f4d54a1edcab924ae9b907d643566dd4d68bd60c3528df958adbbb5163c0c`; script `2fe34b693e7298525538fe1d580a90f31db39d6dae360c6bf35618995e0c9120`. Output JSON SHA-256 `d5c7da4d0ed93ebc8b6e5b6680e479b81491604394dc7270e62e0512b03b027f`.
