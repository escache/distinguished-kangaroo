# Bitsavers methods corpus backtest

Keys tested: N≥1 (83 puzzles). Live kangaroo: False.

## Method summary

| Method | Tier | Success % | Bitsavers reference |
|--------|------|-----------|---------------------|
| `dp_hash_probe_model` | I | report-only% | Xerox PARC CSL-76-3; Guibas, The Analysis of Hashing Algorithms (1976) |
| `birthday_dp_collision` | I | report-only% | STAN-CS-73-392; Knuth, Sorting and Searching: Errata and Addenda (1973 |
| `urand_jump_table` | II | report-only% | STAN-CS-73-334; Malcolm and Moler, URAND (1973) |
| `interval_arithmetic_r2_window` | II | 100.0% | STAN-CS-68-96; Smith, Interval Arithmetic Determinant Evaluation (1968 |
| `all_possible_regressions_r2` | III | report-only% | IBM CSC 36.Y12; Efficient Calculation of All Possible Regressions (196 |
| `svd_least_squares_r2` | II | report-only% | STAN-CS-67-73; Golub, Least Squares, Singular Values and Matrix Approx |
| `von_neumann_rejection_r2` | III | report-only% | STAN-CS-72-254; Forsythe, Von Neumann's Comparison Method (1972) |
| `karatsuba_strassen_cost` | III | report-only% | STAN-CS-70-157; Algorithms for Matrix Multiplication (1970); Knuth err |

## Analysis measurements

### `dp_hash_probe_model`

```json
{
  "pass": true,
  "rows": [
    {
      "capacity": 769,
      "entries": 384,
      "load_factor": 0.4993,
      "measured_insertion": 1.2838541666666667,
      "measured_successful": 1.2838541666666667,
      "predicted_successful": 1.3862943611198906,
      "predicted_unsuccessful": 2.0,
      "success_within_15pct": true
    },
    {
      "capacity": 521,
      "entries": 384,
      "load_factor": 0.737,
      "measured_insertion": 1.84375,
      "measured_successful": 1.84375,
      "predicted_successful": 1.8483924814931874,
      "predicted_unsuccessful": 4.0,
      "success_within_15pct": true
    },
    {
      "capacity": 431,
      "entries": 384,
      "load_factor": 0.891,
      "measured_insertion": 2.3645833333333335,
      "measured_successful": 2.3645833333333335,
      "predicted_successful": 2.5584278811044956,
      "predicted_unsuccessful": 10.000000000000002,
      "success_within_15pct": true
    }
  ],
  "seed": 7
}
```

### `birthday_dp_collision`

```json
{
  "expected": 80.21210478819201,
  "monte_carlo_mean": 81.58825,
  "pass": true,
  "relative_error": 0.01715632840506856,
  "seed": 11,
  "slots": 4096,
  "trials": 4000
}
```

### `urand_jump_table`

```json
{
  "HALFM": 2147483648,
  "IA": 1686629717,
  "IC": 907633385,
  "S": 2.3283064365386963e-10,
  "lcg_jumps": [
    72,
    89,
    44,
    92,
    86,
    32,
    77,
    41,
    83,
    68,
    44,
    34,
    34,
    43,
    44,
    92,
    33,
    83,
    51,
    54,
    65,
    83,
    68,
    88,
    58,
    56,
    86,
    91,
    69,
    41,
    53,
    73
  ],
  "lcg_mean": 63.34375,
  "lcg_spread": 0.3167376704431768,
  "live": false,
  "modulus": 4294967296,
  "power_two_jumps": [
    1,
    2,
    4,
    8,
    16,
    32,
    64,
    128,
    256,
    512,
    1024,
    2048,
    4096,
    8192,
    16384,
    32768,
    65536,
    131072,
    262144,
    524288,
    1048576,
    2097152,
    4194304,
    8388608,
    16777216,
    33554432,
    67108864,
    134217728,
    268435456,
    536870912,
    1073741824,
    2147483648
  ],
  "power_two_mean": 134217727.96875,
  "power_two_spread": 3.109126351828391,
  "seed": 13,
  "smoke_recovered": null,
  "target_mean": 64.0,
  "width": 16384
}
```

### `all_possible_regressions_r2`

```json
{
  "best_subsets": [
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap1",
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap2",
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap3",
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap4",
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap5",
        "gap6"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap5",
        "gap7"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap5",
        "gap8"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap1",
        "gap2",
        "gap5"
      ]
    },
    {
      "mape": 2.098833945543342,
      "n": 9,
      "subset": [
        "gap1",
        "gap3",
        "gap5"
      ]
    }
  ],
  "fused_r2_mape_in_sample_constants": 0.7099742877796819,
  "metrics_note": "Subset scores are strict pre-target LOO; fused_r2 uses constants fit on all solved keys, including each target.",
  "min_n": 95,
  "pool": [
    "anchor",
    "gap1",
    "gap2",
    "gap3",
    "gap4",
    "gap5",
    "gap6",
    "gap7",
    "gap8"
  ],
  "strict_pre_target": true,
  "subsets_evaluated": 511
}
```

### `svd_least_squares_r2`

```json
{
  "coefficient_max_relative_difference": 7.61702398432887e-13,
  "condition_number": 1037.390535258747,
  "hardcoded_coefficients": [
    0.111534,
    -0.091765
  ],
  "min_n": 95,
  "normal_equation_coefficients": [
    0.11212291278473115,
    -0.16033103343251126
  ],
  "qr_coefficients": [
    0.11212291278473273,
    -0.16033103343263339
  ],
  "rows": 9,
  "strict_pre_target_loo_mape": 1.0757311795082267
}
```

### `von_neumann_rejection_r2`

```json
{
  "acceptance_rate": 0.21939447125932426,
  "exploratory": true,
  "ks_statistic": 0.13177777777777777,
  "residual_count": 9,
  "samples": 1000,
  "seed": 17
}
```

### `karatsuba_strassen_cost`

```json
{
  "actionable": false,
  "basis": "Rule-of-thumb next power-of-two crossover assuming linear Karatsuba overhead; not measured.",
  "estimated_crossover_limbs": 8,
  "karatsuba_recursive_products": 9,
  "limb_bits": 64,
  "limbs": 4,
  "pays_off_at_4x64": false,
  "schoolbook_word_products": 16
}
```

### `interval_arithmetic_r2_window`

```json
{
  "anchor_crosscheck": {
    "backend": "gmpy2.iroot",
    "exact": true,
    "levels": [
      3,
      4,
      5,
      6,
      7,
      8
    ],
    "mismatches": [],
    "n_range": [
      1,
      160
    ]
  },
  "anchor_integer_exact": true,
  "center": 3124.986377656726,
  "coverage_pct": 0.02,
  "enclosure_hi": 3124.986377656755,
  "enclosure_lo": 3124.9863776566976,
  "half_width": 2.864908310584724e-11,
  "half_width_fraction_of_band": 4.583873278726063e-13,
  "n": 105,
  "rounding_negligible": true
}
```

## Reproducible commands

```bash
python3 research/ctheory/backtest_bitsavers_methods.py
python3 -m pytest -q tests/test_bitsavers_methods.py
```