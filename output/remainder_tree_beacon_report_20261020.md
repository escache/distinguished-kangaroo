# Deeper remainder and permutation-tree beacon test

## Question

Do deeper cubic decompositions or permutations of remainder coordinates reveal a parameter pattern in solved puzzle keys that is absent from keys sampled within the same advertised ranges?

## Test contract

The 17 locally solved tiers from #67 through #135 were analyzed. For each key, the four top-level remainder roots `D1`, `Delta2`, `delta3`, and `delta4` were normalized by the square of their parent anchor. Each remainder was cubic-split twice more. The feature family included normalized roots, child/grandchild coefficients and normalized residuals, all six pairwise order indicators of the four roots, and all 24 complete root-order permutations. For scalar features, both corpus means and trends with puzzle number were tested. Six constant statistics were excluded, leaving **64** nonconstant statistics.

The full family was evaluated on **3,000** control corpora (seed 20261020), with each control key sampled uniformly from the same tier interval as its corresponding solved key. The maximum absolute standardized deviation over all 64 statistics was recomputed for every control corpus. This calibrates the search across the family; a small raw p-value for one selected feature would not be enough.

## Result

The strongest observed statistic was the trend of the second-level residual of `D1`, at `|z|=1.769` (raw two-sided empirical p≈0.078). The observed family maximum was equaled or exceeded in **98.77%** of control corpora (familywise empirical p≈0.988). No tested deeper coordinate or permutation pattern is an unusual beacon relative to the range-matched null. The raw JSON records all statistics and the top 15 features.

This is a bounded negative result for this family and corpus. It does not establish independent or full-entropy generation, exclude all possible tree features, or rule out a specific weak generator. The same solved keys have been used in prior exploratory work; this is a calibrated retrospective screen, not a fresh prospective prediction of #71 or #140.

## Structural interpretation

The cubic split `x = r^3 + c*r^2 + d` is exact and reversible. Repeating it, or permuting its coordinates, rearranges information already present in a known scalar. At unsolved tiers, high anchors such as `S5..S9=1` are forced by the advertised range; they cannot identify a private key. A useful tree feature would require a reproducible, cross-key relationship that survives controls and then predicts a new held-out key. This test found none.

Reproduce: `python3 -m research.analysis.remainder_tree_beacon_20261020`. The deeper-decomposition tests also passed (`python3 -m pytest -q tests/test_deeper_decomposition.py`, 7 passed). Input SHA-256: CSV `d8f84ac0c35bc4f10b163ed9ee6b21538a393d943e734fdca8726d846b23b7c4`; `ctheory.py` `9b8aaa6d87ef11569180c5d4c7948434f81ddd2c053f4f224fc5a1dedefb8a20`; script `89dccbf3ffca5a5d3cdaf235665b97a660646838fbd4a89776596000ec39eece`; output JSON `2773a7ac974eaabbe3cbc9c9c6c1feb36287f8d78b1bfd9f69678f3c70ec1c6f`.
