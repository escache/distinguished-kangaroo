# Kangaroo and C-Theory

The original workstream: solve Bitcoin puzzle private keys with Pollard's kangaroo
method, and try to narrow the search with a cubic decomposition called C-Theory.

Read [Evidence and claims](Evidence-and-Claims.md) alongside this page — the
narrowing half of the story was retracted on an open branch.

For the **post-slot** D1 kangaroo cost model (`min_search_ops_bits ≈ max(20.93, n/3 + 2.38)`),
see [Post-slot scaling analysis](../docs/scaling-analysis.md).

## The pipeline

```
data/original_binary_input.txt          distinguished-point dump
        │  dp_parser.py
        ▼
   parse / classify / crossref          solve.py
        │  collision.py
        ▼
   collision → d = k_tame + dist_tame − dist_wild
```

When no collision exists yet, the pipeline instead exports a search
configuration for a GPU solver:

```
Phase 0   anchors S3…S8 from N alone          ctheory.py
Phase 1   R2 hypotheses (FUSED, TRAILING)     ctheory.py, research.py
Phase 2   feasible Δ2 → R1                    phase2.py, phase2_search.py
Phase 3   D1 kangaroo per slot                wrapped_export.py → GPU config
```

## `kangaroo_solver/` module map

**Solver core**

| Module | Role |
| --- | --- |
| `kangaroo.py` | Pollard kangaroo, with an optional native backend |
| `phase.py` | Two-phase tame/wild execution and tame-table export |
| `collision.py` | Tame/wild classification and key recovery from a collision |
| `secp256k1.py` | Pure-Python curve arithmetic, `verify_private_key`, `recover_private_key` |
| `fast_ec.py` | Backend selection: `coincurve`/libsecp256k1, optional `kangaroo_fast` native herd. `KANGAROO_NATIVE=0` forces Python, `KANGAROO_GLV=1` enables GLV |
| `glv.py`, `ec_decompose.py` | GLV endomorphism scalar multiplication, and a comparison against the C-Theory split |
| `pwsk.py` | Prior-Weighted Stratified Kangaroo — degrades to uniform kangaroo on a flat prior |

**Distinguished points**

| Module | Role |
| --- | --- |
| `dp_parser.py` | Parses the binary DP dump into x-coordinates plus distance metadata |
| `dp_gap_decoder.py` | Decodes gap/ladder metadata between DPs |
| `relation_bundle.py` | Builds an L3 relation bundle from the DP artifact |

**C-Theory**

| Module | Role |
| --- | --- |
| `ctheory.py` | The hierarchy, the `VERIFIED` table, `TRAILING_138`, `decompose_full()`, `fused_r2()`, `phase3_mode()`, `d1_kangaroo_budget()` |
| `phase2.py` | Feasible `R1`/`Δ2` intervals for a puzzle range |
| `phase2_search.py` | Ranked Phase-2 candidates against the target pubkey |
| `research.py` | Strategic Δ2 hints, D1 centres, `SearchNarrowing`, the TRAILING chain |
| `wrapped_export.py` | Slot builders per tier (`minimal`, `focus`, `narrow`, `wrapped`) with diversity capping |
| `wrapped_kangaroo.py` | CPU executors for wrapped-CT and D1 searches |
| `d1_narrowing.py` | D1 interval presets (`high_n_minmax`, `two_phase_high_n`) plus leave-one-out audits |
| `confidence.py` | Tier recommendation from backtest hit rates |
| `bec.py` | Bounded ECDLP Certificate envelope for manifests |
| `set_bits.py`, `cli_clustering.py` | CLI fingerprint, popcount and clustering audits |

**Targets and cost**

| Module | Role |
| --- | --- |
| `puzzle_db.py` | Loads `puzzle_targets.csv` into `PuzzleTarget` records |
| `block1.py` | Block 1 / Aranyn ECDLP constants |
| `gpu_cost.py` | Throughput profiles, `estimate_batch()`, Vultr plan table, `PLAYBOOK_COMPLETION_FACTOR = 2.5` |
| `export.py`, `reduction.py`, `reduction_export.py` | Solver config and multi-target export, search-window ranking |
| `bit_flip_hunt.py`, `bip32.py` | Address-only bit-flip methods, BIP32 oracle helpers |

## The four root CLIs

### `solve.py` — distinguished points

```bash
python3 solve.py parse solver_data/original_binary_input.txt -o output/
python3 solve.py crossref solver_data/original_binary_input.txt
python3 solve.py classify solver_data/original_binary_input.txt --puzzle 135
python3 solve.py solve solver_data/original_binary_input.txt --puzzle 135
python3 solve.py block1 solver_data/original_binary_input.txt
python3 solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt
```

Target selection flags: `--puzzle`, `--block1`, `--range-min/--range-max`,
`--trailing-range`, `--trailing-bits`.

### `decompose.py` — C-Theory decomposition

```bash
python3 decompose.py key 0x<hex>            # 5-level decomposition + round-trip
python3 decompose.py tier 135               # anchors and the enumeration frontier
python3 decompose.py bands 135              # γ3 bands and their R2 ranges
python3 decompose.py delta2 135 --r2 31704 --c2 0
python3 decompose.py phase2 135 --r2 31704 --c2 0
```

`decompose.py tier 135` is the fastest way to see the current state of the search:

```
Deterministic (no search):
  S5 = 1, S4 = 3, S3 = 31, γ5 = 2, γ4 = 0, δ4 = 4

γ3 bands (priority order): (2, 1, 3)
  γ3=2: R2 ∈ [31,713, 32,673]  (961 values)

R2 hypotheses:
  FUSED     ≈ 31,341
  TRAILING  = 32,003  (γ3=2 δ3=290)

  verify_private_key(TRAILING, P) = False
```

That last line is the honest summary of the TRAILING hypothesis.

### `run_ctheory.py` — orchestration

Self-test, then export, then hunt. Logs to `output/ctheory_run.log`.

```bash
python3 run_ctheory.py --tier focus --goal gpu_hunt
python3 run_ctheory.py --export-only --tier minimal
```

Flags: `--tier {minimal,focus,quick,normal,wide}`,
`--goal {gpu_hunt,blind_backtest,budget_smoke}`, `--no-trailing`, `--workers`,
`--max-configs`.

### `puzzle_research.py` — constraint graph and key statistics

```bash
python3 puzzle_research.py all
```

Writes `output/constraint_graph.json`, `puzzle_key_stats.json`,
`hypothesis_results.json` and `puzzle_research.md`.

## `research/` subdirectories

| Directory | Contents |
| --- | --- |
| `research/ctheory/` | Analysis, backtests, GPU export, hunts, validation. `export_ctheory_gpu_d1.py` is the primary export path; `export_ctheory_phase3.py` is deprecated. |
| `research/puzzles/` | Per-target hunts: `hunt_puzzle135.py`, `hunt_puzzle71.py`, `hunt_block1.py`, `hunt_signer.py`, `try_all_puzzle_keys.py` |
| `research/chain/` | On-chain tracing: relationship maps, fanout traces, an Esplora round-robin client |
| `research/harvest/` | ECDSA signature harvesting from early 50-BTC coinbase spends |
| `research/scans/` | Address, UTXO and message scanners against public APIs |
| `research/analysis/` | ECDLP reduction research, GLV comparison, range applicability, Schnorr/ECDSA comparison, `search_160_block1_relation.py` |
| `research/frameworks/` | The unified keyspace reference implementation |

Remember the [launcher pattern](Repository-Map.md#the-launcher-pattern): the root
copies of these names are shims.

## The standard workflows

```bash
# Backtest the predictors against the 82-key corpus
python3 backtest_ctheory.py
python3 backtest_hunt_pipeline.py
python3 backtest_phase3_space.py

# Confidence and self-tests
python3 validate_ctheory_confidence.py
python3 analyze_ctheory_puzzle135.py --self-test
python3 scripts/validate_ctheory_math.py

# Export GPU slots for #135
python3 export_ctheory_gpu_d1.py --tier minimal                       # 1 slot
python3 export_ctheory_gpu_d1.py --tier focus                         # 96 slots
python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset high_n_minmax

# Figures for the manuscript
python3 scripts/plot_ctheory_figures.py
```

## Target status

| Target | State | Constraint |
| --- | --- | --- |
| #135 | unsolved on `main`; [a draft branch records a verified key](Branch-cursor-puzzle135-solution-c7e2.md) | Pubkey exposed, so kangaroo applies: ≈2^67–68 operations |
| #140–#160 | unsolved, pubkeys known | Classical kangaroo; #140 is ≈2^70 |
| #71 | unsolved, address only | No pubkey — kangaroo cannot run at all |
| Block 1 `w` | unsolved | One signature gives `w ≡ A + B·d (mod n)`: one equation, two unknowns |
| #160 / `solve_user_signature` | unsolved | The signature's nonce scalar *is* #160's private key, so recovering it is the same ECDLP |

### #160 ↔ Block 1

Both targets are manual-nonce signatures, so all four unknown scalars (`w`, `d_aranyn`,
`k160`, `d_user`) are affine in `(w, k)` and every linear tie between the two puzzles
collapses to `α·w + β·k + γ ≡ 0 (mod n)`, i.e. `α·W + β·K = −γ·G` on public data.
`search_160_block1_relation.py` sweeps that space; a hit would make one ECDLP solve both.
Current runs (`output/relation_160_block1*.md`) are null over the searched bounds — the
two ECDLPs stay independent.

## Related pages

* [GPU deployment](GPU-Deployment.md) — running the exported slots on real hardware
* [Evidence and claims](Evidence-and-Claims.md) — what the decomposition does and does not buy
* [Glossary](Glossary.md) — every term used above
