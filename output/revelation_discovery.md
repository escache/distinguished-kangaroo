# Revelation method discovery — solved puzzle keys

Corpus: **83** keys. Catalog: **15** methods, **9** probes run. Regenerate: `python3 scripts/discover_revelation_methods.py`.

## Ranked signals (executable probes)

| Rank | Method | score | significant | detail |
|---|---|---|---|---|
| 1 | TRAILING / DP-gap ladder | 0.500 | yes | TRAILING in #135 range: True; TRAILING is k135: False; TRAILING R2 err vs FUSED: 2.1% |
| 2 | FUSED R2 LOO prediction | 0.294 | no | ±1%: 5/17, ±3%: 12/17, mean err 2.10% |
| 3 | LOO Δ₂ ratio narrowing | 0.286 | no | Δ₂/R₂² in LOO middle tercile: 2/7 |
| 4 | GLV half-width bit lengths | 0.001 | no | mean GLV bits 61.0 vs random 61.0 |
| 5 | Weak PRNG / vanity seed replay | 0.000 | no | sample 20,000 seeds on N≥40 (44 tiers): 0 verified hits, 0 seeds hit ≥2 tiers |
| 6 | Hash-chain k_n = H(k_{n-1}) mod tier | 0.000 | no | 0/128 adjacent hash-chain hits (expected ~0 by chance) |
| 7 | Affine map on consecutive keys | 0.000 | no | mean integer-ratio residual 0.2476; random mean 0.2474 |
| 8 | Tier fractional position clustering | 0.000 | no | KS=0.0747 p=0.727; random p min=0.006 |
| 9 | 18 deterministic bit transforms | 0.000 | no | zlib ratio real=7.2371 random mean=7.2108 |

Methods with significant signal: `metadata_trailing`.

## Full method catalog

| ID | Category | Status | Module | Description |
|---|---|---|---|---|
| `weak_prng_generator` | generator | partial | `analyze_creator_generator.py, weak_entropy_families.py` | Replay broken PRNGs (Profanity, MT19937, masked KDF) against all pubkeys. |
| `hash_chain` | generator | untested | `revelation_discovery` | Test whether each key is a digest of the previous solved key. |
| `affine_consecutive` | generator | untested | `revelation_discovery` | Fit k_j ≈ a·k_i + b across adjacent solved tiers. |
| `tier_position_bias` | statistical | tested | `puzzle_research.py` | KS test on (k-lo)/(hi-lo) vs uniform — position in bit-range. |
| `unified_keyspace_transforms` | statistical | partial | `research/frameworks/unified_keyspace_framework_algorithm.py` | Entropy/compressibility of key trajectory vs null model. |
| `metadata_trailing` | metadata | tested | `kangaroo_solver/dp_gap_decoder.py, scripts/investigate_trailing.py` | Hunt-artifact metadata correlates with puzzle tiers (not k itself). |
| `sparse_peel_tree` | auxiliary | tested | `research/sparse_key_peel_tree.py` | Algebraic peel hits #1 and #6 only — not consecutive puzzle schedule. |
| `slot_loo_delta2` | ctheory | tested | `backtest_all_keys_slots.py` | Leave-one-out Δ₂/R₂² hints vs true remainder (honest hunt metric). |
| `cross_key_masking` | statistical | tested | `analyze_key_masking_hypothesis.py` | Common bit patterns across keys — falsified on corpus. |
| `sequence_autocorr` | statistical | tested | `puzzle_research.py` | Tier-normalized key sequence vs independent uniform null. |
| `modular_residue_bias` | modular | tested | `kangaroo_solver/unimath_insights.py` | Small-prime residue and quadratic-residue histograms. |
| `glv_anomaly` | ecdlp | tested | `kangaroo_solver/glv.py` | Balanced λ-decomposition bit lengths vs random scalars. |
| `pubkey_bit_flip` | ecdlp | partial | `hunt_bit_flip.py` | Structured flips on hash160 — for unsolved address-only puzzles. |
| `lattice_hnp` | ecdlp | untested | `analyze_lattice_candidates.py` | Requires ≥8 signatures per wallet — not puzzle-corpus native. |
| `fused_r2_predictor` | ctheory | tested | `kangaroo_solver/ctheory.py, backtest_ctheory.py` | Cross-tier R2 extrapolation — ~54% within ±1% (weak). |

## Recommendations

- **metadata_trailing**: Metadata reveals hunt structure; use for prioritization not key recovery.
- **fused_r2_predictor**: Weak Tier-II prior only; k135 falsified TRAILING/FUSED priors.
- **slot_loo_delta2**: Honest hunt prior — weak if rate ≈ 0.33.
- **glv_anomaly**: No GLV shortcut unless components anomalously small.
- **weak_prng_generator**: GPU exhaustive Profanity/Randstorm sweep if any multi-tier seed hits.
- **hash_chain**: Investigate witnesses; else deprioritize hash-chain model.
- **affine_consecutive**: Low signal expected; integer ratios not near integers.
- **tier_position_bias**: Clustered tier positions would narrow kangaroo center.
- **unified_keyspace_transforms**: Low compressibility → no simple transform chain across tiers.

## Interpretation

Cross-key value structure is extensively falsified on this corpus. Credible remaining revelation paths: (1) **generator weakness** not visible in key-to-key stats — exhaustive Profanity/weak-entropy GPU sweeps; (2) **metadata/OSINT** around TRAILING/DP gaps — hunt prioritization, not k; (3) **sparse ORIG peel** — touches #1/#6 only, not a consecutive schedule.
