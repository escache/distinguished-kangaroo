# C-Theory undecomposed remainder levels

After the standard cubic tower, each level leaves a **remainder coordinate** that the hunt pipeline treats as opaque. This report maps those coordinates and applies one `decompose_remainder()` step to each.

## Standard tower vs undecomposed remainders

```
k  = R₁³ + C₁·R₁² + D₁          ← D₁ undecomposed (Phase 3 kangaroo)
R₁ = R₂³ + C₂·R₂² + Δ₂          ← Δ₂ undecomposed (Phase 2 search)
R₂ = S₃³ + γ₃·S₃² + δ₃          ← δ₃ undecomposed
S₃ = S₄³ + γ₄·S₄² + δ₄          ← δ₄ undecomposed
S₄ = S₅³ + γ₅·S₅² + δ₅          ← δ₅ undecomposed
S₅ = S₆³ + γ₆·S₆² + δ₆          ← δ₆ (extended levels 6–8)
...
```

The **R/S chain** is fully decomposed by `decompose_full()` / `decompose_extended()`. Only the **remainder digits** at each level stay undecomposed until Phase 2/3 search or optional `decompose_remainder()` recursion.

## Corpus summary (one further decomp step per remainder)

| Level | Remainder | n | recursable | mean fill (val/R²) | orig range bits | after 1-step bits | C₀ counts {0,1,2} | grows? |
|-------|-----------|--:|-----------:|-------------------:|----------------:|------------------:|-------------------:|-------:|
| L1 | D1 | 83 | 77 | 0.469 | 30.6 | 30.6 | {21,26,27} | 64% |
| L2 | Δ2 | 83 | 65 | 0.398 | 10.0 | 9.7 | {19,23,17} | 42% |
| L3 | δ3 | 83 | 29 | 0.280 | 2.8 | 2.3 | {5,5,5} | 18% |
| L4 | δ4 | 83 | 1 | 0.033 | 0.3 | 0.1 | {0,0,0} | 0% |
| L5 | δ5 | 83 | 0 | 0.000 | 0.0 | 0.0 | {0,0,0} | 0% |
| L6 | δ6 | 83 | 0 | 0.000 | 0.0 | 0.0 | {0,0,0} | 0% |
| L7 | δ7 | 83 | 0 | 0.000 | 0.0 | 0.0 | {0,0,0} | 0% |
| L8 | δ8 | 83 | 0 | 0.000 | 0.0 | 0.0 | {0,0,0} | 0% |

**Fill ratio** = remainder ÷ parent R² (how far into the Phase 2/3 interval the true value sits). **Grows?** = fraction of keys where one `decompose_remainder` step *increases* the product of sub-range sizes (entropy conservation — almost always yes for hunt-sized remainders).

## Example: puzzle #135

| Level | Value (hex) | bits | parent R | fill | → R₀ | C₀ | ε | 1-step product bits |
|-------|-------------|-----:|---------:|-----:|-----:|---:|---:|--------------------:|
| L1 D1 | `0x38A5125560384606397ECB2` | 90 | 33,408,134,995,656 | 0.982 | 1,030,923,855 | 1 | 483,710,010,737,764,450 | 91.4 |
| L2 Δ2 | `0x6797059` | 27 | 32,207 | 0.105 | 477 | 0 | 90,580 | 28.3 |
| L3 δ3 | `0x1EE` | 9 | 31 | 0.514 | 7 | 3 | 4 | 10.2 |
| L4 δ4 | `0x4` | 3 | 3 | 0.444 | 1 | 3 | 0 | 2.6 |
| L5 δ5 | `0` | 0 | 1 | 0.000 | 0 | 0 | 0 | 0.0 |
| L6 δ6 | `0` | 0 | 1 | 0.000 | 0 | 0 | 0 | 0.0 |
| L7 δ7 | `0` | 0 | 1 | 0.000 | 0 | 0 | 0 | 0.0 |
| L8 δ8 | `0` | 0 | 1 | 0.000 | 0 | 0 | 0 | 0.0 |

### Recursion tree on D₁ (#135, depth ≤ 6)

Each node: `rem = R₀³ + C₀·R₀² + ε` → children on R₀ and ε.

```json
{
  "rem": 1095669992983440262514076850,
  "bits": 90,
  "leaf": false,
  "r0": 1030923855,
  "c0": 1,
  "eps": 483710010737764450,
  "children": [
    {
      "rem": 1030923855,
      "bits": 30,
      "leaf": false,
      "r0": 1010,
      "c0": 0,
      "eps": 622855,
      "children": [
        {
          "rem": 1010,
          "bits": 10,
          "leaf": false,
          "r0": 10,
          "c0": 0,
          "eps": 10,
          "children": [
            {
              "rem": 10,
              "bits": 4,
              "leaf": false,
              "r0": 2,
              "c0": 0,
              "eps": 2,
              "children": [
                {
                  "rem": 2,
                  "bits": 2,
                  "leaf": true
                },
                {
                  "rem": 2,
                  "bits": 2,
                  "leaf": true
                }
              ]
            },
            {
              "rem": 10,
              "bits": 4,
              "leaf": false,
              "r0": 2,
              "c0": 0,
              "eps": 2,
              "children": [
                {
                  "rem": 2,
                  "bits": 2,
                  "leaf": true
                },
                {
                  "rem": 2,
                  "bits": 2,
                  "leaf": true
                }
              ]
            }
          ]
        },
        {
          "rem": 622855,
          "bits": 20,
          "leaf": false,
          "r0": 85,
          "c0": 1,
          "eps": 1505,
          "children": [
            {
              "rem": 85,
              "bits": 7,
              "leaf": false,
              "r0": 4,
              "c0": 1,
              "eps": 5,
              "children": [
                {
                  "rem": 4,
                  "bits": 3,
                  "leaf": false,
                  "r0": 1,
                  "c0": 3,
                  "eps": 0,
                  "children": [
                    {
                      "rem": 1,
                      "bits": 1,
                      "leaf": true
                    },
                    {
                      "rem": 0,
                      "bits": 0,
                      "leaf": true
                    }
                  ]
                },
                {
                  "rem": 5,
                  "bits": 3,
                  "leaf": false,
                  "r0": 1,
                  "c0": 4,
                  "eps": 0,
                  "children": [
                    {
                      "rem": 1,
                      "bits": 1,
                      "leaf": true
                    },
                    {
                      "rem": 0,
                      "bits": 0,
                      "leaf": true
                    }
                  ]
                }
              ]
            },
            {
              "rem": 1505,
              "bits": 11,
              "leaf": false,
              "r0": 11,
              "c0": 1,
              "eps": 53,
              "children": [
                {
                  "rem": 11,
                  "bits": 4,
                  "leaf": false,
                  "r0": 2,
                  "c0": 0,
                  "eps": 3,
                  "children": [
                    {
                      "rem": 2,
                      "bits": 2,
                      "leaf": true
                    },
                    {
                      "rem": 3,
                      "bits": 2,
                      "leaf": true
                    }
                  ]
                },
                {
                  "rem": 53,
                  "bits": 6,
                  "leaf": false,
                  "r0": 3,
                  "c0": 2,
                  "eps": 8,
                  "children": [
                    {
                      "rem": 3,
                      "bits": 2,
                      "leaf": true
                    },
                    {
                      "rem": 8,
                      "bits": 4,
                      "leaf": false,
                      "r0": 2,
                      "c0": 0,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 2,
                          "bits": 2,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    }
                  ]
                }
              ]
            }
          ]
        }
      ]
    },
    {
      "rem": 483710010737764450,
      "bits": 59,
      "leaf": false,
      "r0": 784985,
      "c0": 1,
      "eps": 499131442600,
      "children": [
        {
          "rem": 784985,
          "bits": 20,
          "leaf": false,
          "r0": 92,
          "c0": 0,
          "eps": 6297,
          "children": [
            {
              "rem": 92,
              "bits": 7,
              "leaf": false,
              "r0": 4,
              "c0": 1,
              "eps": 12,
              "children": [
                {
                  "rem": 4,
                  "bits": 3,
                  "leaf": false,
                  "r0": 1,
                  "c0": 3,
                  "eps": 0,
                  "children": [
                    {
                      "rem": 1,
                      "bits": 1,
                      "leaf": true
                    },
                    {
                      "rem": 0,
                      "bits": 0,
                      "leaf": true
                    }
                  ]
                },
                {
                  "rem": 12,
                  "bits": 4,
                  "leaf": false,
                  "r0": 2,
                  "c0": 1,
                  "eps": 0,
                  "children": [
                    {
                      "rem": 2,
                      "bits": 2,
                      "leaf": true
                    },
                    {
                      "rem": 0,
                      "bits": 0,
                      "leaf": true
                    }
                  ]
                }
              ]
            },
            {
              "rem": 6297,
              "bits": 13,
              "leaf": false,
              "r0": 18,
              "c0": 1,
              "eps": 141,
              "children": [
                {
                  "rem": 18,
                  "bits": 5,
                  "leaf": false,
                  "r0": 2,
                  "c0": 2,
                  "eps": 2,
                  "children": [
                    {
                      "rem": 2,
                      "bits": 2,
                      "leaf": true
                    },
                    {
                      "rem": 2,
                      "bits": 2,
                      "leaf": true
                    }
                  ]
                },
                {
                  "rem": 141,
                  "bits": 8,
                  "leaf": false,
                  "r0": 5,
                  "c0": 0,
                  "eps": 16,
                  "children": [
                    {
                      "rem": 5,
                      "bits": 3,
                      "leaf": false,
                      "r0": 1,
                      "c0": 4,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 1,
                          "bits": 1,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    },
                    {
                      "rem": 16,
                      "bits": 5,
                      "leaf": false,
                      "r0": 2,
                      "c0": 2,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 2,
                          "bits": 2,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    }
                  ]
                }
              ]
            }
          ]
        },
        {
          "rem": 499131442600,
          "bits": 39,
          "leaf": false,
          "r0": 7932,
          "c0": 1,
          "eps": 13864408,
          "children": [
            {
              "rem": 7932,
              "bits": 13,
              "leaf": false,
              "r0": 19,
              "c0": 2,
              "eps": 351,
              "children": [
                {
                  "rem": 19,
                  "bits": 5,
                  "leaf": false,
                  "r0": 2,
                  "c0": 2,
                  "eps": 3,
                  "children": [
                    {
                      "rem": 2,
                      "bits": 2,
                      "leaf": true
                    },
                    {
                      "rem": 3,
                      "bits": 2,
                      "leaf": true
                    }
                  ]
                },
                {
                  "rem": 351,
                  "bits": 9,
                  "leaf": false,
                  "r0": 7,
                  "c0": 0,
                  "eps": 8,
                  "children": [
                    {
                      "rem": 7,
                      "bits": 3,
                      "leaf": false,
                      "r0": 1,
                      "c0": 6,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 1,
                          "bits": 1,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    },
                    {
                      "rem": 8,
                      "bits": 4,
                      "leaf": false,
                      "r0": 2,
                      "c0": 0,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 2,
                          "bits": 2,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    }
                  ]
                }
              ]
            },
            {
              "rem": 13864408,
              "bits": 24,
              "leaf": false,
              "r0": 240,
              "c0": 0,
              "eps": 40408,
              "children": [
                {
                  "rem": 240,
                  "bits": 8,
                  "leaf": false,
                  "r0": 6,
                  "c0": 0,
                  "eps": 24,
                  "children": [
                    {
                      "rem": 6,
                      "bits": 3,
                      "leaf": false,
                      "r0": 1,
                      "c0": 5,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 1,
                          "bits": 1,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    },
                    {
                      "rem": 24,
                      "bits": 5,
                      "leaf": false,
                      "r0": 2,
                      "c0": 4,
                      "eps": 0,
                      "children": [
                        {
                          "rem": 2,
                          "bits": 2,
                          "leaf": true
                        },
                        {
                          "rem": 0,
                          "bits": 0,
                          "leaf": true
                        }
                      ]
                    }
                  ]
                },
                {
                  "rem": 40408,
                  "bits": 16,
                  "leaf": false,
                  "r0": 34,
                  "c0": 0,
                  "eps": 1104,
                  "children": [
                    {
                      "rem": 34,
                      "bits": 6,
                      "leaf": false,
                      "r0": 3,
                      "c0": 0,
                      "eps": 7,
                      "children": [
                        {
                          "rem": 3,
                          "bits": 2,
                          "leaf": true
                        },
                        {
                          "rem": 7,
                          "bits": 3,
                          "leaf": true
                        }
                      ]
                    },
                    {
                      "rem": 1104,
                      "bits": 11,
                      "leaf": false,
                      "r0": 10,
                      "c0": 1,
                      "eps": 4,
                      "children": [
                        {
                          "rem": 10,
                          "bits": 4,
                          "leaf": true
                        },
                        {
                          "rem": 4,
                          "bits": 3,
                          "leaf": true
                        }
                      ]
                    }
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

## Verdict: further decomp steps

| Remainder | Hunt phase | Further `decompose_remainder`? | Narrows search? |
|-----------|------------|-------------------------------:|----------------:|
| D₁ | Phase 3 kangaroo | Yes — always bijective | **No** — product range ≥ R₁² |
| Δ₂ | Phase 2 scan | Yes | **No** — product range ≥ R₂² |
| δ₃…δ₈ | Anchor bands only | Yes (usually tiny) | **No** — bands already fixed by γ |

Optional recursion reorganizes the same entropy into more coordinates (see `analyze_deeper_decomposition_limits.py`). It never reduces the Pollard kangaroo budget at Phase 3 because you must still search every sub-coordinate whose ranges multiply back to the original interval.

Reproduce: `python3 analyze_undecomposed_levels.py`
