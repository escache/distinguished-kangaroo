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
  "lcg_jumps": [
    95,
    74,
    54,
    65,
    37,
    72,
    61,
    86,
    82,
    92,
    71,
    64,
    42,
    54,
    95,
    71,
    62,
    68,
    68,
    61,
    68,
    55,
    51,
    75,
    34,
    45,
    81,
    50,
    60,
    63,
    44,
    42
  ],
  "lcg_mean": 63.8125,
  "lcg_spread": 0.252030121970739,
  "live": false,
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
  "selection_uniformity": {
    "lcg": 0.0,
    "power_two": 0.0
  },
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
  "current_fused_r2_mape": 0.7099742877796819,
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
  "normal_loo_mape": 1.0757311794826672,
  "qr_coefficients": [
    0.11212291278473258,
    -0.16033103343261423
  ],
  "qr_loo_mape": 1.0757311794826672,
  "rows": 9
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
  "anchor_float_crosscheck": 3010,
  "anchor_integer_exact": true,
  "anchor_tower": 3010,
  "center": 3124.986377656726,
  "coverage_pct": 0.02,
  "enclosure_hi": 3187.486105209861,
  "enclosure_lo": 3062.486650103591,
  "half_width": 62.49972755313502,
  "half_width_fraction_of_band": 1.000000000000008,
  "n": 105,
  "rounding_negligible": true
}
```

## Reproducible commands

```bash
python3 research/ctheory/backtest_bitsavers_methods.py
python3 -m pytest -q tests/test_bitsavers_methods.py
```