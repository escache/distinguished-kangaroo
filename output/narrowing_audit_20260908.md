# Search narrowing audit — 2026-09-08

The tested focus export does not demonstrate useful puzzle coverage. A modest high-N R2 prediction effect remains worth investigating, but it does not validate the exact R1/Delta2 slots sent to the GPU. No unsolved key was recovered.

## Scope and reproducibility

Command: `python3 scripts/audit_narrowing_20260908.py` (about one second, Python standard library and repository code). Raw results: `output/narrowing_audit_20260908.json`; source checksums, environment, bounds and limitations: `output/narrowing_audit_20260908.manifest.json`. Manifest passed the computation-audit validator. This extracted directory has no Git metadata, so no commit or dirty-state claim is available.

Existing solver and research files were not changed. The audit adds its own script and three output files. It performs no network queries, GPU work or transactions. Status assertions below concern the local dataset, not current blockchain state.

## 1. The advertised LOO test has coefficient leakage

`research/ctheory/backtest_ctheory.py:86` and `:96` ignore their supplied training rows and call the production `fused_r2`. Although the gap and local regression components use lower-numbered keys, `kangaroo_solver/ctheory.py:499` hardcodes a global fit explicitly described as fitted through #135. Removing the target from other components does not remove it from this fit. Historical choices of bandwidth, weights and cutoffs also have not been independently held out.

For N>=95, the current +/-2% window hits 9/9 known keys. Refitting the global regression using only solved N>=67 keys strictly below each target reduces this to 8/9 (#110 misses). The exact uniform interval masses sum to 4.69 expected hits in that second calculation. This is a potentially interesting small-sample observation, not evidence of a guaranteed band or a validated predictive advantage: model selection used the same historical corpus. Puzzle-number order also need not equal discovery-time order.

## 2. Compare window hits against the amount of keyspace included

R2 is the integer ninth root of k. Consequently an inclusive R2 band [a,b] covers the exact key interval [a^9,(b+1)^9-1], intersected with the puzzle range. The audit independently checks each observed membership using these powers and counts the corresponding integer interval width. Fractions below use floating-point division only after exact integer counting.

| Existing model, 44 solved keys N>=40 | Observed hits | Uniform expected hits for the same windows |
| --- | ---: | ---: |
| +/-1% | 28 | 26.88 |
| +/-2% | 32 | 31.17 |
| +/-3% | 34 | 36.52 |
| +/-5% | 42 | 43.19 |

The aggregate results do not show a large advantage over uniform coverage. The high-N subgroup is more favorable, as described above. Minimum window half-width of two R2 integers makes low-N windows especially broad; combining low and high N hides this distinction. These are baseline coverage comparisons, not formal significance tests: fitted windows and target data are dependent.

## 3. Broad R2 success does not imply exported-slot success

Called `build_focus_slots(n, max_slots=96, exclude_n=n)` for each known-pubkey target #105, #110, #115, #120, #125, #130 and #135. Every returned slot used D1 mode. Reconstructed each actual scalar interval as `R1^3 + C1*R1^2 + [d1_lo,d1_hi]` using the repository's puzzle-bound clipping. None of the seven known keys lies in any of its 96 intervals: **0/7 coverage**, before running any kangaroo search.

The exclusion removes the target from ratio calibration; it does not remove later solved keys or undo other fitted constants. Thus this is an operational coverage diagnostic, not a fully blind historical backtest. Even with those favorable limitations, these selected slots missed all seven keys. Other tiers and larger slot budgets were not tested.

For #140, the union of these 96 intervals has 1,138,915,553,717,646,521,015,023,211,694 integers, or **1.6342636712142713e-12** of the full puzzle interval (roughly one part in 612 billion). This is a uniform-baseline fraction, not an established probability for the actual key. Per-slot completion estimates are conditional on the key being in a slot; they are not estimates of time to solve the whole puzzle.

## 4. Local #135 status resolved

The private key recorded for #135 passes the repository's pure-Python secp256k1 verification against its recorded public key. This resolves the README/wiki disagreement in favor of a locally verified key. It does not establish who found it, how it was found, or current on-chain status. No external cryptography library was installed; verification is conditional on the existing EC implementation.

## Research implication

The missing validation is joint coverage of the actual scalar intervals, not just R2 accuracy. The residual high-N effect deserves a frozen, independently evaluated predictor before it is used to justify exact Delta2 choices. Reusing six or seven observed normalized remainders supplies candidate points, but broad R2-band backtests do not establish that those points contain future keys.

The cheapest discriminating next experiment is a frozen end-to-end slot-selection rule evaluated against independent uniform synthetic corpora and genuinely untouched puzzle observations, reporting covered scalar mass and work at the same budget. A synthetic experiment could quantify selection artifacts; it could not by itself prove predictability of future real puzzles. The present audit supplies no evidence that purchasing more compute for these 96 slots would overcome the coverage problem.
