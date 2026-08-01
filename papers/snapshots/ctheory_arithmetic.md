# C-Theory arithmetic — machine-checked results

Corpus: **82** solved puzzle keys. Seed `20260730`. Regenerate: `python3 scripts/verify_ctheory_theorems.py`.

## Theorem 1 — coefficient bounds are arithmetic

| anchor R | max possible C | P(C maximal) |
|---|---|---|
| 1 | 6 | 1.429e-01 |
| 2 | 4 | 1.579e-01 |
| 3 | 4 | 2.703e-02 |
| 4 | 3 | 2.131e-01 |
| 5 | 3 | 1.758e-01 |
| 10 | 3 | 9.366e-02 |
| 100 | 3 | 9.934e-03 |
| 1,000,000 | 3 | 1.000e-06 |
| 17,592,186,044,416 | 3 | 5.684e-14 |

- 20,000 uniform random integers: **0** violations of `C <= 3 + 3//R` or `D < R^2`.

| subset | keys | C1 maximal: exp / obs | C2 maximal: exp / obs | max C1 (at R1) | max C2 (at R2) |
|---|---|---|---|---|---|
| all | 82 | 1.81 / 1 | 5.27 / 3 | 6 (R1=1) | 6 (R2=1) |
| N>=20 | 63 | 0.05 / 0 | 2.87 / 2 | 2 (R1=121) | 3 (R2=4) |
| N>=67 | 16 | 0.00 / 0 | 0.03 / 0 | 2 (R1=103400396) | 2 (R2=214) |

## Theorem 2 — nested radicals collapse

`floor(floor(k**(1/3))**(1/3)...)` vs `floor(k**(1/3**level))`: **0** mismatches in 12,000 trials.

## Theorem 3 — when the anchor formula is exact

| level | divisor 3^l | tiers exact for every k | observed misses | expected misses |
|---|---|---|---|---|
| 3 | 27 | 75/82 | 1 | 2.06 |
| 4 | 81 | 82/82 | 0 | 0.00 |
| 5 | 243 | 82/82 | 0 | 0.00 |
| 6 | 729 | 82/82 | 0 | 0.00 |
| 7 | 2,187 | 82/82 | 0 | 0.00 |
| 8 | 6,561 | 82/82 | 0 | 0.00 |

- Exactness criterion `miss <=> k >= (A+1)**(3**l)` held on every key (0 violations).
- The single S3 miss is at N=63: the formula breaks at `5**27 = 7,450,580,596,923,828,125`, which covers the top **38.4%** of that tier.

## Corollary — anchor information content (bits)

| N | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| 67 | 20.06 (1,090,188) | 3.81 (14) | 0.00 (1) | 0.00 (1) | 0.00 (1) |
| 100 | 31.06 (2,232,704,818) | 7.36 (164) | 1.00 (2) | 0.00 (1) | 0.00 (1) |
| 130 | 41.06 (2,286,289,733,306) | 10.69 (1,654) | 1.00 (2) | 0.00 (1) | 0.00 (1) |
| 135 | 42.72 (7,258,517,455,506) | 11.25 (2,429) | 0.00 (1) | 0.00 (1) | 0.00 (1) |
| 160 | 51.06 (2,341,160,686,904,598) | 14.02 (16,659) | 1.00 (2) | 0.00 (1) | 0.00 (1) |

## Corollary — the feasible R2 lattice is a plain integer range

| N | lattice size | 9th-root range size | identical | range |
|---|---|---|---|---|
| 130 | 1,654 | 1,654 | yes | [20,642, 22,295] |
| 135 | 2,429 | 2,429 | yes | [30,339, 32,767] |

## Control — 5 draws of uniform random keys in the same tiers

| law | real | random min | random mean | random max | of |
|---|---|---|---|---|---|
| `roundtrip` | 82 | 82 | 82.0 | 82 | 82 |
| `c1_small` | 80 | 76 | 78.4 | 81 | 82 |
| `c2_small` | 75 | 71 | 74.2 | 77 | 82 |
| `d1_bound` | 82 | 82 | 82.0 | 82 | 82 |
| `delta2_bound` | 82 | 82 | 82.0 | 82 | 82 |
| `s3_formula` | 81 | 78 | 79.6 | 81 | 82 |
| `s4_formula` | 82 | 82 | 82.0 | 82 | 82 |
| `s5_formula` | 82 | 82 | 82.0 | 82 | 82 |
| `s6_formula` | 82 | 82 | 82.0 | 82 | 82 |
| `s7_formula` | 82 | 82 | 82.0 | 82 | 82 |
| `s8_formula` | 82 | 82 | 82.0 | 82 | 82 |

Laws where the real corpus beats every random draw: **none**.

## Do the digits look designed?  (63 keys, N >= 20)

| digit | samples | KS statistic | p vs U[0,1) |
|---|---|---|---|
| `d1_over_r1sq` | 63 | 0.1011 | 0.518 |
| `delta2_over_r2sq` | 63 | 0.1214 | 0.292 |
| `delta3_over_s3sq` | 55 | 0.1740 | 0.063 |

| coefficient | observed (0/1/2+) | expected | chi^2 (dof 2) | p |
|---|---|---|---|---|
| `c1` | 22/21/20 | 21.0/21.0/21.0 | 0.095 | 0.953 |
| `c2` | 25/20/18 | 21.0/21.0/21.0 | 1.238 | 0.538 |

Statistics rejecting uniformity at the 1% level: **none**.

## Theorem 4 — slot budget

| N | anchors x coeffs | widest slot | tower cost (>=) | plain kangaroo | overhead | affordable slots | prior needed |
|---|---|---|---|---|---|---|---|
| 67 | 2^22.06 | 2^44.67 | 2^44.72 | 2^34.06 | 2^10.67 | 2^11.00 | 11.06 bits |
| 80 | 2^26.39 | 2^53.33 | 2^53.39 | 2^40.56 | 2^12.83 | 2^13.17 | 13.22 bits |
| 100 | 2^33.06 | 2^66.67 | 2^66.72 | 2^50.56 | 2^16.17 | 2^16.50 | 16.56 bits |
| 115 | 2^38.06 | 2^76.67 | 2^76.72 | 2^58.06 | 2^18.67 | 2^19.00 | 19.06 bits |
| 130 | 2^43.06 | 2^86.67 | 2^86.72 | 2^65.56 | 2^21.17 | 2^21.50 | 21.56 bits |
| 135 | 2^44.72 | 2^90.00 | 2^90.06 | 2^68.06 | 2^22.00 | 2^22.33 | 22.39 bits |
| 140 | 2^46.39 | 2^93.33 | 2^93.39 | 2^70.56 | 2^22.83 | 2^23.17 | 23.22 bits |
| 150 | 2^49.72 | 2^100.00 | 2^100.06 | 2^75.56 | 2^24.50 | 2^24.83 | 24.89 bits |
| 160 | 2^53.06 | 2^106.67 | 2^106.72 | 2^80.56 | 2^26.17 | 2^26.50 | 26.56 bits |

### Radix generalisation (evaluated at N=135)

| radix b | cost exponent (b+1)/2b | prior exponent 1/2b | tower ops | prior needed |
|---|---|---|---|---|
| 2 | 0.7500 | 0.2500 | 2^101.31 | 33.8 bits |
| 3 | 0.6667 | 0.1667 | 2^90.06 | 22.4 bits |
| 4 | 0.6250 | 0.1250 | 2^84.43 | 16.7 bits |
| 5 | 0.6000 | 0.1000 | 2^81.06 | 13.2 bits |
| 8 | 0.5625 | 0.0625 | 2^75.99 | 8.1 bits |
| 16 | 0.5312 | 0.0312 | 2^71.80 | 3.9 bits |

## Prior ledger at N=135

Total slots 2^44.72; affordable within the plain kangaroo budget 2^22.33; the level-2 anchor R2 can supply at most 11.25 bits.

| slots enumerated | prior asserted | total cost | speedup vs plain kangaroo | within budget |
|---|---|---|---|---|
| 1 | 44.72 bits | 2^45.72 | 2^22.33 | yes |
| 96 | 38.14 bits | 2^52.31 | 2^15.75 | yes |
| 1,195 | 34.50 bits | 2^55.95 | 2^12.11 | yes |
| 2,429 | 33.48 bits | 2^56.97 | 2^11.09 | yes |
| 7,287 | 31.89 bits | 2^58.55 | 2^9.50 | yes |

**All checks passed: True**
