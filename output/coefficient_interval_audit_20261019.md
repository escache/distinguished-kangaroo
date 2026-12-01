# Cubic coefficients over unsolved puzzle intervals

The relevant identity at every level is `x = s^3 + gamma*s^2 + delta`, with `s = floor(cuberoot(x))`, `gamma = floor((x-s^3)/s^2)`, and `0 <= delta < s^2`. A coefficient computed from a solved key is an exact encoding of that key, but prediction requires showing the same coefficient for every key in the unsolved interval.

For a puzzle tier N, the allowed private keys lie in `[2^(N-1), 2^N-1]`. I evaluated the existing `decompose_extended` function at both endpoints. Each anchor is monotone, so these endpoints give exact minimum and maximum anchors. I enumerated every integer between the resulting S3 endpoints to find the complete possible gamma4 set, and likewise used the S4 interval for gamma5. This includes resets at perfect cubes.

| Unsolved tier | S3 possibilities | S4 possibilities | gamma4 possibilities | gamma5 possibilities |
|---:|---:|---:|---:|---:|
| 71 | 6 | 1 | 5 | 0 |
| 76 | 6, 7 | 1 | 5, 6 | 0 |
| 86 | 8, 9 | 2 | 0 | 1 |
| 97 | 11, 12 | 2 | 0, 1 | 1 |
| 129 | 26, 27 | 2, 3 | 4, 0 | 1, 2 |
| 131 | 28 | 3 | 0 | 2 |
| 140 | 35, 36 | 3 | 0, 1 | 2 |
| 160 | 59, 60 | 3 | 3 | 2 |

For all unsolved tiers through 160, S5 through S9 are exactly 1. Therefore gamma6 through gamma9 and delta6 through delta9 are exactly 0; decomposing S6 at level 7, S7 at level 8, and S8 at level 9 yields `(1, 0, 0)`. These are algebraic consequences of the tier bounds and do not distinguish candidate keys. Gamma5 is also fixed for all listed tiers except the boundary tier 129; when S5=1, gamma5 equals S4-1 and delta5=0.

The S3 and gamma4 possibilities above are useful for rejecting an inconsistent decomposition, but they do not identify seed or source entropy. For example, all `2^70` allowed keys in tier 71 have the same S3, S4, gamma4, and gamma5 values. The unknown remainders and lower decomposition coordinates retain the key variation.

Reproduce with `decompose_extended(p.range_min)` and `decompose_extended(p.range_max)` from `kangaroo_solver.ctheory` for each unsolved `p` in `load_puzzles()`. Enumerate `cubic_split(s3)[1]` for every S3 in the endpoint interval and `cubic_split(s4)[1]` for every S4 in its endpoint interval. `python3 -m pytest -q tests/test_deeper_decomposition.py` passed: 7 tests.
