# Research Paper Prompts — Distinguished Kangaroo / agentflow / shor-sim

**Purpose:** Copy-paste prompts for generating **full-length academic research papers** (8,000–15,000 words each, excluding references) for every novel method tested and validated in this repository.

**Repository:** `distinguished-kangaroo` (July 2026)  
**Evidence tiers (use in every paper):**

| Tier | Meaning | How to report |
|------|---------|---------------|
| **I** | Proven / exact on corpus | State as theorem or empirical law with 82/82 (or stated n/n) verification |
| **II** | Heuristic with LOO or partial validation | Report hit rates, confidence intervals, and failure cases |
| **III** | Tested and falsified | Frame as negative result; document zero-hit scans and corrected costing |

**Reproducibility requirement (every paper):** Include an Appendix with exact CLI commands from this repo, pytest file paths, and snapshot hashes under `papers/snapshots/`.

---

## Master Prompt (prepend to any method-specific prompt below)

```
You are writing a full-length academic research paper suitable for submission to a peer-reviewed venue (e.g., IACR ePrint, Financial Cryptography, USENIX Security workshop, or a systems/security journal). Write in formal academic English. Use LaTeX-style math where appropriate.

MANDATORY STRUCTURE (all sections required):
1. Title and author block (anonymous for review)
2. Abstract (250–350 words): problem, method, key quantitative results, honest limitations
3. Keywords (5–8)
4. Introduction: motivation, research questions, contributions bullet list, paper roadmap
5. Background and Related Work: secp256k1/ECDLP or relevant domain; distinguish from prior art
6. Method / Formalism: definitions, algorithms (pseudocode), complexity analysis
7. Implementation: module paths, data structures, integration points
8. Experimental Design: corpus (82 solved Bitcoin puzzle keys N=1..130), LOO protocol, falsification protocol
9. Results: tables with exact metrics from snapshots; figures described in caption text
10. Discussion: what is proved vs heuristic vs falsified; threat to validity; ethical notes (puzzle funds)
11. Conclusion and Future Work
12. References (≥15, mix of crypto classics and 2020–2026 quantum/EC work)
13. Appendix A: Reproducibility commands (`python3 -m pytest -q`, specific backtest scripts)
14. Appendix B: Full metric tables (LOO per-puzzle where applicable)
15. Appendix C: Source file index

WRITING RULES:
- Never claim puzzle #135, #71, or Block 1 w is solved — all remain UNSOLVED as of July 2026.
- Distinguish "lossless re-encoding" from "key prediction" — C-Theory does not break ECDLP.
- Report corrected Phase 3 costing (~2^47 ops/slot direct D1 kangaroo), not superseded wrapped-CT ~2^28.9 estimate.
- Cite this repository's modules by path (e.g., `kangaroo_solver/ctheory.py`).
- Include at least 3 algorithm pseudocode blocks and 5 tables.
- Target length: 8,000–15,000 words.
- Tone: rigorous, falsification-friendly; celebrate negative results where applicable.

PRIMARY SOURCES TO READ (summarize, do not invent metrics):
- papers/bitcoin_research_manuscript.md
- papers/CTHEORY_CHEATSHEET.md
- papers/snapshots/*.md
- Relevant tests/ and implementation files cited in the method prompt
```

---

# Part A — C-Theory / Bitcoin Puzzle Methods

---

## Paper 1: C-Theory — Five-Level Hierarchical Cubic Decomposition of secp256k1 Private Keys

**Evidence tier:** I (primary), with Tier II downstream uses  
**Suggested title:** *C-Theory: A Lossless Five-Level Cubic Hierarchy for Bitcoin Puzzle Private Keys*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper introducing C-Theory as a novel structural decomposition of secp256k1 scalars k for Bitcoin puzzle keys.

CORE MATHEMATICAL CLAIM (Tier I):
k  = R₁³ + C₁·R₁² + D₁
R₁ = R₂³ + C₂·R₂² + Δ₂
R₂ = S₃³ + γ₃·S₃² + δ₃
S₃ = S₄³ + γ₄·S₄² + δ₄
S₄ = S₅³ + γ₅·S₅² + δ₅

For hunt tiers N≥67: C₁, C₂ ∈ {0,1,2}, D₁ < R₁², Δ₂ < R₂².

EMPIRICAL RESULTS TO REPORT:
- 82/82 solved keys: exact round-trip reconstruct (decompose_full → reconstruct_full)
- 81/82: S₃ = ⌊2^((N−1)/27)⌋ exact
- C₁/C₂ ∈ {0,1,2} for N≥67: 100% (16/16 keys)
- At N=135: anchors collapse (S₃=31, S₄=3, S₅..S₈=1) — no extra search freedom from deep anchors

IMPLEMENTATION:
- kangaroo_solver/ctheory.py (decompose_full, reconstruct_full, decompose_level1–5)
- scripts/validate_ctheory_math.py

VALIDATION:
- tests/test_ctheory_pipeline.py, tests/test_core.py, tests/test_decompose_cli.py
- backtest_ctheory.py → papers/snapshots/ctheory_backtest.md

RESEARCH QUESTIONS:
1. Is the hierarchy a mathematical identity or an empirical coincidence on the puzzle corpus?
2. Does the structure compress search space or only re-index it?
3. How does cubic nesting relate to puzzle bit-length N?

REQUIRED FIGURES:
- Diagram of 5-level hierarchy for puzzle #130 (worked example)
- Bar chart: exact-match rate per level (S₃..S₈)
- Scatter: log₂(R₂) vs N with linear fit log₂(R₂) ≈ 0.1122·N − 0.1408

HONEST LIMITATIONS:
- Validated only on creator-generated puzzle keys, not random scalars
- Does not predict unsolved keys without additional Tier II heuristics
- Not a break of ECDLP — lossless encoding given k

REPRODUCIBILITY:
python3 backtest_ctheory.py
python3 scripts/validate_ctheory_math.py
python3 -m pytest tests/test_ctheory_pipeline.py -q
```

---

## Paper 2: Deterministic Anchor Tower for Puzzle-Tier Indexing (S₃–S₈)

**Evidence tier:** I  
**Suggested title:** *Deterministic Anchor Towers in C-Theory: Puzzle-Tier Geometry Without Key Leakage*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on the anchor tower: deterministic values S_ℓ = ⌊2^((N−1)/3^ℓ)⌋ for ℓ ∈ {3,…,8}, independent of the private key k.

EMPIRICAL RESULTS:
- S₄–S₈: 82/82 exact on solved corpus
- S₃: 81/82 exact (single miss at N=63)
- At N=135: {S₃:31, S₄:3, S₅:3, S₆:1, S₇:1, S₈:1} — anchors provide tier indexing, not narrowing at high N

IMPLEMENTATION:
- kangaroo_solver/ctheory.py: s_anchor_deterministic, s3_deterministic..s8_deterministic, verify_anchor_tower

VALIDATION:
- tests/test_deeper_decomposition.py
- backtest_deeper_decomposition.py → papers/snapshots/deeper_decomposition_backtest.md

THEORETICAL ANGLE:
- Prove or argue why ⌊2^((N−1)/3^ℓ)⌋ emerges from bit-budget allocation across cubic levels
- Contrast "deterministic anchor" vs "key-derived residue" — anchors are publishable before knowing k

FUTURE WORK:
- S₉ with divisor 19683 awaits next solved puzzle for verification

REPRODUCIBILITY:
python3 backtest_deeper_decomposition.py
python3 -m pytest tests/test_deeper_decomposition.py -q
```

---

## Paper 3: FUSED R₂ — Ensemble Regression for Puzzle-Tier Component Prediction

**Evidence tier:** II (quantified LOO)  
**Suggested title:** *FUSED R₂: An Ensemble Predictor for C-Theory Second-Level Residues in Bitcoin Puzzles*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on the FUSED R₂ ensemble predictor:

fused_r2(N) = mean(r2_gap5, r2_gap15, 2^(0.1115·N − 0.0871), 2^((N−1)/9))

EMPIRICAL RESULTS (43 puzzles, N≥40, LOO):
- Mean |error|: 2.56%
- ±1% window hit rate: 53.5% (INSUFFICIENT alone — report as Tier II limitation)
- ±3%: 67.4%; ±5%: 83.7%
- Puzzle #135: FUSED R₂ ≈ 31,341 (rank #1 in feasible lattice)

COMPONENT ANALYSIS:
- gap-5: trailing puzzle R₂ growth ratio
- gap-15: longer baseline
- linear regression: log₂(R₂) = 0.1122·N − 0.1408 (from backtest)
- power law: 2^((N−1)/9)

IMPLEMENTATION:
- kangaroo_solver/ctheory.py: fused_r2, r2_search_window
- tests/test_fused_r2_ranking.py

REQUIRED TABLE:
Full per-puzzle LOO table from papers/snapshots/ctheory_backtest.md (N=40..130)

DISCUSSION:
- Why ±1% fails for production narrowing (53.5% < acceptable threshold)
- Recommended windows: ±3–5% or composite two_phase preset
- TRAILING-derived R₂=32,003 at +2.11% vs FUSED — Tier II metadata only

REPRODUCIBILITY:
python3 backtest_ctheory.py
python3 export_p135_r2_ranked.py
```

---

## Paper 4: Feasible R₂ Lattice Enumeration Under Cubic Band Constraints

**Evidence tier:** I (enumeration correctness), II (ranking)  
**Suggested title:** *Feasible R₂ Lattices: Constraint-Based Enumeration for C-Theory Phase 1 Search*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on enumerating all R₂ values consistent with fixed S₃ anchor and cubic band constraints (γ₃, δ₃ bands) for a given puzzle tier N.

PUZZLE #135 RESULTS:
- 2,429 distinct feasible R₂ values in [30,339 … 32,767]
- S₃=31 fixed by anchor tower
- TRAILING-derived R₂=32,003 at FUSED rank #1324 (+2.11%)

ALGORITHMS:
- enumerate_feasible_r2_lattice(N, s3)
- rank_feasible_r2_by_fused(lattice, N)

IMPLEMENTATION:
- kangaroo_solver/research.py

VALIDATION:
- tests/test_fused_r2_ranking.py, tests/test_deeper_decomposition.py
- backtest_deeper_decomposition.py

COMPLEXITY:
- Analyze enumeration cost vs naive 2^((N-1)/9) window
- Slot budget interaction with GPU tier exports (96-slot cap)

REPRODUCIBILITY:
python3 backtest_deeper_decomposition.py
python3 export_p135_r2_ranked.py
```

---

## Paper 5: Two-Phase R₂ Search Narrowing with Leave-One-Out Validation

**Evidence tier:** II  
**Suggested title:** *Two-Phase R₂ Narrowing: Composable Filters for Bitcoin Puzzle Search with Quantified LOO Risk*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on the two_phase R₂ narrowing algorithm:

Phase 1: γ₃=1 ∩ FUSED±1%  → 626 R₂ values
Phase 2: γ₃=2 ∩ FUSED±3% \ Phase1  → 569 R₂ values
Union: 1,195 R₂ (50.8% reduction from 2,429)

LOO RESULTS (N≥75, 12 puzzles):
- two_phase: 6/12 (50.0%) — covers TRAILING band
- fused_1pct alone: 4/12 (33.3%) — misses TRAILING
- full lattice: 12/12 (100%)

GPU COSTING:
- narrow tier: 96 slots, ~347h wall time at published external RTX 4090 throughput; provider price required
- Default export preset for production hunts

IMPLEMENTATION:
- kangaroo_solver/research.py: two_phase_narrow_r2, SearchNarrowing, NARROW_PRESETS
- tests/test_search_narrowing.py
- analyze_search_narrowing.py → papers/snapshots/search_narrowing_ladder.md

REQUIRED TABLE:
Full preset ladder from search_narrowing_ladder.md (full, drop_g3_3, gamma3_seq, fused_3pct, fused_1pct, gamma3_1, two_phase)

DISCUSSION:
- Complement design: Phase 2 recovers LOO misses from aggressive Phase 1
- TRAILING inclusion as operational requirement, not ground truth

REPRODUCIBILITY:
python3 analyze_search_narrowing.py
python3 -m pytest tests/test_search_narrowing.py -q
```

---

## Paper 6: High-N D₁ Ratio Band Narrowing (high_n_minmax)

**Evidence tier:** II  
**Suggested title:** *Calibrated D₁/R₁² Ratio Bands for High-Tier Bitcoin Puzzle Search*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on D₁ window narrowing via calibrated ratio band:

D₁/R₁² ∈ [0.3167, 0.7744]  (from solved puzzles #105–#130)

EMPIRICAL RESULTS:
- 54% D₁ width reduction per slot
- LOO phase-1: 4/6 on #105–#130 holdout
- two_phase_high_n complement: 6/6 union coverage

IMPLEMENTATION:
- kangaroo_solver/d1_narrowing.py: narrowed_d1_interval, HIGH_N_D1_RATIO_MIN/MAX
- tests/test_d1_narrowing.py
- analyze_d1_narrowing.py

INTEGRATION:
- Combines with two_phase R₂ narrowing in GPU export:
  export_ctheory_gpu_d1.py --d1-preset high_n_minmax
  export_ctheory_gpu_d1.py --d1-preset two_phase_high_n

DISCUSSION:
- Contrast with falsified blind universal D₁/R₁² heuristics (0.02–1.0 spread) — Tier III
- Risk of excluding true key if creator distribution shifts at N>130

REPRODUCIBILITY:
python3 analyze_d1_narrowing.py
python3 -m pytest tests/test_d1_narrowing.py -q
```

---

## Paper 7: CLI Fingerprint — Quantized Decomposition Fingerprints for Key Clustering

**Evidence tier:** I (uniqueness), III (narrowing falsified)  
**Suggested title:** *CLI Fingerprints: Unique Cubic Decomposition Signatures Across 82 Bitcoin Puzzle Keys*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on the CLI fingerprint tuple:
(γ₃, C₁, C₂, quantile(D₁/R₁²), popcount(D₁), D₁ & 0xFFFF)

EMPIRICAL RESULTS:
- 82/82 unique fingerprints on full corpus (Tier I)
- LOO collisions (N≥67): 0/16 — no cross-key collision in holdout
- Popcount ±15% narrowing band: 5/16 hit — FALSIFIED for search narrowing (Tier III)

IMPLEMENTATION:
- kangaroo_solver/set_bits.py: cli_fingerprint, hamming_int
- tests/test_set_bits_analysis.py, tests/test_cli_clustering.py

USE CASES (valid):
- Key cataloging, deduplication, cross-wallet clustering
- Audit trail in relation bundles

INVALID USE CASES (document as falsified):
- Search space reduction via popcount bands
- Predicting unsolved key fingerprints from N alone

REPRODUCIBILITY:
python3 analyze_set_bits.py
python3 analyze_cli_clustering.py
```

---

## Paper 8: Relation Bundle (L3) — Typed Evidence Packaging for ECDLP Hunt Campaigns

**Evidence tier:** I (schema), II/III (embedded hypotheses)  
**Suggested title:** *Relation Bundles: A Typed Evidence Schema for Bitcoin ECDLP Hunt Campaigns*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on the Relation Bundle (RB) schema — a JSON artifact linking:
- Distinguished-point binary metadata
- TRAILING bit splits (LOW71, REST106, DIST32)
- C-Theory decomposition hypotheses
- Ranked search windows with cost estimates

SCHEMA:
- kangaroo_solver/relation_bundle.py: build_relation_bundle, RB_SCHEMA_VERSION

KEY FINDINGS TO EMBED:
- TRAILING verifies as #135 key: FALSE (Tier III)
- Decomposition of TRAILING integer is exact; integer is not ground-truth k₁₃₅
- GLV splits: does not alone narrow interval below 128+128 bits

VALIDATION:
- tests/test_bec_export.py, tests/test_cli_clustering.py
- export_relation_bundle.py

POSITIONING:
- Not a cryptographic proof system — audit/evidence interchange format
- Enables reproducible hunt manifests across GPU fleet

REPRODUCIBILITY:
python3 export_relation_bundle.py
```

---

## Paper 9: Bounded ECDLP Certificate (BEC) — Audit Envelopes for GPU Hunt Manifests

**Evidence tier:** I (structure)  
**Suggested title:** *Bounded ECDLP Certificates: Tamper-Evident Audit Envelopes for Structured Kangaroo Hunts*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on BEC — an audit envelope for GPU hunt manifests containing:
- Corpus version hash
- Sigma calibration references (FUSED, D₁ bands)
- Per-slot attestations
- Embedded falsification registry (wrapped CT, TRAILING-as-key, popcount narrowing)

IMPLEMENTATION:
- kangaroo_solver/bec.py
- tests/test_bec_export.py (96 lines of assertions)

CONTRIBUTION:
- Bridges research claims (Tier I/II/III) to operational GPU configs
- Honest complexity accounting prevents superseded wrapped-CT estimates in production

COMPARE TO:
- SBOM / provenance standards in supply chain
- Cryptographic commitment schemes (BEC is audit, not zero-knowledge)

REPRODUCIBILITY:
python3 -m pytest tests/test_bec_export.py -q
```

---

## Paper 10: ECDLP Reduction Window Ranking from Binary Metadata

**Evidence tier:** II (ranking), III (metadata as keys)  
**Suggested title:** *ECDLP Reduction Window Ranking: Cost-Ordered Search from Distinguished-Point Metadata*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on ranking candidate search windows from TRAILING metadata splits by estimated Pollard kangaroo cost.

IMPLEMENTATION:
- kangaroo_solver/reduction.py
- research/analysis/ecdlp_reduction_research.py

RESULTS:
- TRAILING 66-bit window vs full 256-bit: ~2^95 ops speedup estimate
- GLV decomposition (kangaroo_solver/glv.py): 0/6 solved keys N≥105 have both halves <64 bits
- 11 DP x-coordinates from binary artifact; 0 collisions

BINARY ARTIFACT:
- Opens with ASCII "any relation?"
- 138 trailing bits: 0x677c41c59a37363851bba21a2db1a8eb95

FALSIFIED (Tier III):
- TRAILING, rest106, DP distances as direct key candidates

REPRODUCIBILITY:
python3 research/analysis/ecdlp_reduction_research.py
python solve.py parse data/original_binary_input.txt
```

---

## Paper 11: Falsification of Wrapped CT Kangaroo at High Puzzle Tiers

**Evidence tier:** III (primary contribution)  
**Suggested title:** *Wrapped CT Kangaroo: A Negative Result for Clustered D₁ Search at N≥105*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a **negative-results paper** on Wrapped CT — a Phase 3 variant that clusters shifted D₁ residues into span ≈ 3·R₁·W.

ORIGINAL CLAIM:
span = 3·R₁·W, speedup ≈ √(R₁²/span) → optimistic ~2^28.9 ops/slot

FALSIFICATION:
- Live hunt: 0/27 hits at W=7 for N≥105
- Corrected costing: ~2^47 ops/slot via direct D1 kangaroo
- Mode d1_kangaroo superseded wrapped CT for N≥105

IMPLEMENTATION:
- kangaroo_solver/wrapped_kangaroo.py, wrapped_ct_window in ctheory.py
- tests/test_phase3_space_backtest.py, tests/test_integrated_phase3_backtest.py

METHODOLOGICAL CONTRIBUTION:
- Document trial-and-error correction in costing models
- "Algebraic structure on historical puzzles ≠ automatic compression for future puzzles"

REPRODUCIBILITY:
python3 backtest_phase3_space.py
python3 backtest_integrated_phase3.py
```

---

## Paper 12: Strategic Δ₂ Hints and Gap-5 Sequence Prediction

**Evidence tier:** II  
**Suggested title:** *Strategic Δ₂ Hints: Sequence-Based Priors for C-Theory Phase 2 Enumeration*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on Δ₂ candidate prioritization using trailing-prime decomposition and gap-5 puzzle-tier R₂ growth ratios.

IMPLEMENTATION:
- kangaroo_solver/research.py: strategic_delta2_hints, sequence_delta2_gap5_predict, trailing_prime_hypothesis
- kangaroo_solver/phase2_search.py
- tests/test_phase2_search.py

RESULTS:
- True Δ₂ for #130 included in hint set
- TRAILING Δ₂ for #135: 55,703,163 (Tier II metadata)
- Phase 2 feasibility math: ~59M ops per slot

REPRODUCIBILITY:
python3 backtest_hunt_pipeline.py
python3 -m pytest tests/test_phase2_search.py -q
```

---

## Paper 13: Bit-Flip Hunt Methods for Address-Only Puzzles (#71)

**Evidence tier:** III  
**Suggested title:** *Bit-Flip Enumeration for Address-Only Bitcoin Puzzles: A Systematic Falsification Study*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a negative-results paper on six alternative key enumeration strategies for puzzle #71 (no public key):
- Gray-code walks
- BFS Hamming balls
- TRAILING-mask flips
- FUSED-derived D₁ flips

RESULTS:
- General method: <10 hits in test bounds — falsified
- LOW71±24b scan: 16.8M keys, 0 hits
- Puzzle #71 remains unsolved at ~2^70.5 classical complexity

IMPLEMENTATION:
- kangaroo_solver/bit_flip_hunt.py
- tests/test_bit_flip_hunt.py, tests/test_shift_window_hunt.py

REPRODUCIBILITY:
python3 hunt_bit_flip.py
python3 -m pytest tests/test_bit_flip_hunt.py -q
```

---

## Paper 14: Creator-Method Oracle — Testing Deterministic Key Generation Hypotheses

**Evidence tier:** III (no generator found)  
**Suggested title:** *The Creator-Method Oracle: Falsifying Shared Generators in the Bitcoin Puzzle Series*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a paper on cataloging fast deterministic generators and testing whether any fits keys 1..70 and predicts 75..130.

RESULTS:
- No generator in catalog fits 1..70 and predicts 75..130
- Evidence compatible with independent uniform draws per tier
- 849-line audit: analyze_creator_generator.py

POSITIONING:
- Rules out large class of "creator backdoor" hypotheses
- Supports uniform high-bit entropy model for unsolved tiers

REPRODUCIBILITY:
python3 analyze_creator_generator.py
```

---

## Paper 15: Puzzle Research Hypothesis Framework — Falsification-Driven ECDLP Research

**Evidence tier:** Meta-methodology  
**Suggested title:** *A Falsification-Driven Hypothesis Framework for Bitcoin Puzzle Research*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a methodology paper on the constraint-graph hypothesis runner separating:
- ECDSA algebraic constraints (1 DOF)
- Puzzle key-generation statistics

RESULTS:
- 35 distinct theories tested (Appendix D of bitcoin_research_manuscript.md)
- ~⅓ confirmed structural laws (Tier I)
- ~⅓ weak heuristics (Tier II)
- ~⅓ falsified (Tier III)

IMPLEMENTATION:
- puzzle_research.py → output/hypothesis_results.json

CONTRIBUTION:
- Reproducible portfolio approach vs single-hypothesis fixation
- Evidence tier taxonomy as scientific practice in cryptanalytic research

REPRODUCIBILITY:
python3 puzzle_research.py
```

---

## Paper 16: Cubic Primitive Layers (L0–L5) — Composable Search Primitives from C-Theory

**Evidence tier:** Design memo (L2–L4 implemented)  
**Suggested title:** *Cubic Primitive Layers: From C-Theory Structural Laws to Composable ECDLP Search Artifacts*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a systems/architecture paper proposing five composable layers:
- L0: Cubic Layer Index (CLI) — Tier I codec
- L1: Tier Surface Σ(N) — Tier II calibrated bands
- L2: Hunt Slot (HS) — composable search primitive
- L3: Relation Bundle — evidence schema
- L4: Bounded ECDLP Certificate — audit envelope
- L5: (future) Distributed hunt orchestration

SOURCE:
- papers/cubic_primitive_layers.md

IMPLEMENTATION STATUS:
- L2–L4: wrapped_export.py, relation_bundle.py, bec.py
- L0/L1: specified, not fully isolated as modules

EMPIRICAL PROBES:
- 79 distinct tier-code classes for 82 keys
- CLI wider than raw k but more searchable

REPRODUCIBILITY:
Read papers/cubic_primitive_layers.md; run export_ctheory_gpu_d1.py --tier narrow
```

---

## Paper 17: Unified Keyspace Framework — Deterministic 256-Bit Trajectory Exploration

**Evidence tier:** Framework (implementation exists; limited pytest)  
**Suggested title:** *A Unified Keyspace Framework for Deterministic secp256k1 Trajectory Analysis*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a theoretical/framework paper on 18 callable transformations F_k over 256-bit state (S_i = (H_i, B_i, X_i, M_i)) with schedulers and uniform-random null model.

IMPLEMENTATION:
- research/frameworks/unified_keyspace_framework_algorithm.py (~900 lines)

METHODS (document all 18):
Pure-index mapping, linear increment, XOR/Hamming masks, SHA-256 chaining, etc.

HONEST STATUS:
- No dedicated pytest suite
- Not applied to solve puzzles — rigorous trajectory vs null-model comparison tool

REPRODUCIBILITY:
python3 research/frameworks/unified_keyspace_framework_algorithm.py
```

---

## Paper 18: Integrated Distinguished Kangaroo Pipeline — Engineering Contribution

**Evidence tier:** Integration (not novel algorithm)  
**Suggested title:** *An Integrated Distinguished-Point Pipeline for Bitcoin Puzzle ECDLP Recovery*

```
[Use Master Prompt above]

METHOD-SPECIFIC INSTRUCTIONS:

Write a systems paper (not claiming novel kangaroo) on end-to-end integration:
DP parse → tame/wild classification → collision recovery → JeanLucPons/RCKangaroo export

OPTIMIZATIONS:
- Cached jumps, scaled herd, adaptive DP mask, negation map

RESULTS:
- √-law calibration: ops ≈ 2^(W/2 + 1.06) (puzzles #65–#130)
- 0 collisions on 11-DP artifact

IMPLEMENTATION:
- solve.py, kangaroo_solver/kangaroo.py, dp_parser.py, export.py
- tests/test_core.py

REPRODUCIBILITY:
python solve.py parse data/original_binary_input.txt
python solve.py export-kangaroo --puzzle 135
```

---

# Part B — shor-sim Methods

---

## Paper 19: Autonomous Self-Improving Classical Shor Simulation Loop

**Evidence tier:** I (reproducible benchmarks)  
**Suggested title:** *Autonomous Self-Improving Classical Simulation of Shor's Algorithm: A Closed-Loop Empirical–Mathematical Framework*

```
[Use Master Prompt above — adapt domain to post-quantum cryptanalysis]

NOTE: A LaTeX draft exists at papers/main.tex — expand to full journal length or treat this prompt as revision guide.

METHOD:
Closed loop: empirical Monte-Carlo → Wilson-bound analysis → rule-based trial tuning → bit-length ramp (+1 bit/generation)

RESULTS:
- Maintains aggregate success ≥ 0.92 while scaling to 28+ bits
- Closed-form: k = ceil(ln(1−p_target) / ln(1−p̂))

IMPLEMENTATION:
- shor_sim/loop.py, improvement.py, analysis.py
- tests/test_loop.py, tests/test_improvement.py, tests/test_shor_analysis.py

REPRODUCIBILITY:
python benchmarks/benchmark.py --seed 2026
python -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --parallel --seed 2026
make -C papers
```

---

## Paper 20: Optimized BSGS Order Finding with Rust Acceleration

**Evidence tier:** I  
**Suggested title:** *Iterative-Deepening Baby-Step Giant-Step for Classical Shor Order Finding at Cryptographic Scales*

```
[Use Master Prompt above]

METHOD:
BSGS order finding in O(√r) vs Brent cycle detection

BENCHMARKS:
- 28–1300× faster than Brent at 16–26 bits
- Enables practical simulation to 36+ bits on single CPU
- Rust crate: rust/shor_fast/

IMPLEMENTATION:
- shor_sim/core.py, rust/shor_fast/src/lib.rs
- tests/test_factor_fast.py
- benchmarks/benchmark.py

REQUIRED TABLE:
Reproduce timing table from benchmarks/benchmark.py --seed 2026

REPRODUCIBILITY:
python3 -m pytest tests/test_factor_fast.py -q
python benchmarks/benchmark.py --seed 2026
```

---

## Paper 21: Quantum Resource Estimation for ECDLP-256 vs Classical Simulation

**Evidence tier:** I (model), comparative  
**Suggested title:** *Quantum vs Classical Resource Analysis for 256-Bit ECDLP: A Complementary Feasibility–Necessity Framework*

```
[Use Master Prompt above]

METHOD:
Surface-code fault tolerance model comparing classical vs quantum ECDLP-256 timelines

RESULTS:
- 256-bit semiprime: ~1.2 min quantum (depth-limited) vs ~10²² years classical
- Anchored to Gidney (2021, 2025) and Google Quantum AI (March 2026)

IMPLEMENTATION:
- shor_sim/quantum.py
- tests/test_quantum.py

POSITIONING:
- Quantum compilation establishes feasibility; classical simulator establishes necessity of quantum formulation

REPRODUCIBILITY:
python -m shor_sim.cli quantum 256
python3 -m pytest tests/test_quantum.py -q
```

---

# Part C — agentflow Methods

---

## Paper 22: Node State Variables (NSV) — Typed Composable Agent Primitives

**Evidence tier:** I (extensive tests)  
**Suggested title:** *Node State Variables: A Typed Composition Layer for Governed Agentic Execution*

```
[Use Master Prompt above — adapt to AI systems / software engineering venue]

METHOD:
Each NSV has in_type → out_type ports; compounds decompose from steps or auto-split UPPER_SNAKE names

IMPLEMENTATION:
- agentflow/nsv.py, examples/nsv_definitions.toml, specs/life_framework_nsv.toml
- tests/test_nsv.py (217 lines)

CONTRIBUTION:
- Port compatibility checking enables composable chains
- Compounds compile to harness flows with tracing/guards

REPRODUCIBILITY:
python3 -m pytest tests/test_nsv.py -q
python3 examples/run_nsv.py
```

---

## Paper 23: Governance-First Agentic Harness — Policy, Gates, and Hash-Chain Audit

**Evidence tier:** I  
**Suggested title:** *AgentFlow: Governance-First Execution for Production Autonomous Agents*

```
[Use Master Prompt above]

METHOD:
Pre-execution policy → post-action gates → SQLite hash-chain audit trail → evidence bundle export

PRIMITIVES:
- Policy: declarative allow/deny (shell patterns, step types)
- Gate: postcondition predicates (AND semantics)
- Ledger: tamper detection via verify_chain()

IMPLEMENTATION:
- agentflow/policy.py, harness.py, runstore.py, gates.py, evidence.py
- tests/test_policy.py, test_harness.py, test_ledger.py, test_governance_v2.py
- docs/FRAMEWORK.md

DIFFERENTIATION:
vs LangGraph/CrewAI: verifiable execution over chat orchestration

REPRODUCIBILITY:
python3 -m pytest tests/test_harness.py tests/test_ledger.py -q
python3 -m agentflow harness examples/deploy.af
```

---

## Paper 24: Executable Graph Specification — Architecture Maps to Typed Execution Graphs

**Evidence tier:** I  
**Suggested title:** *Executable Graph Specifications: Compiling Architecture Maps into Governed Agent Execution Graphs*

```
[Use Master Prompt above]

METHOD:
.graph.yaml/.json architecture maps → knowledge graphs with typed edges, verification relays, consensus rules, lifecycle events

IMPLEMENTATION:
- agentflow/graph_parser.py, graph_compile.py, graph_schema.py, graph_architecture.py, graph_lifecycle.py
- tests/test_graph_spec.py, tests/test_graph_system.py

EXAMPLE:
PROCESS_WAIT_BUFFER_ECHO-style trees → typed ExecutionNode graphs → GraphExecutor

REPRODUCIBILITY:
python3 -m pytest tests/test_graph_system.py -q
```

---

## Paper 25: Life Framework Map Compilation — Dual-Dialect Architecture to .af Programs

**Evidence tier:** I  
**Suggested title:** *Compiling Life Framework Maps into Type-Checked Agent Programs*

```
[Use Master Prompt above]

METHOD:
Two map dialects (integrated + blueprint) → typecheckable .af with relay kinds: Check, Balance, Verification, Verification Relay

IMPLEMENTATION:
- agentflow/life_map.py, life_planner.py, life/map/, life/components/
- tests/test_life_map.py, test_life_af.py, test_life_adapters.py

RESULTS:
- Integrated map: 59 components, 10 sections
- LifeSectionPlanner beats token-overlap planner for init/security goals

REPRODUCIBILITY:
python3 examples/run_life_framework.py
python3 -m pytest tests/test_life_map.py -q
```

---

## Paper 26: The .af Verified Action Language — Compile-Time Gates for Agent Programs

**Evidence tier:** I  
**Suggested title:** *The .af Language: Verified Action Graphs with Compile-Time Gate Validation*

```
[Use Master Prompt above]

METHOD:
Human/agent-authored programs with responsibility, depends_on, produces, compile-time gate predicates

IMPLEMENTATION:
- agentflow/af_parser.py, af_typecheck.py, af_compile.py, af_gates.py
- life/**/*.af
- tests/test_af.py (368 lines), test_af_typecheck.py

EXAMPLES:
security_scan, init_security_memory_process composites

REPRODUCIBILITY:
python3 -m agentflow typecheck examples/deploy.af
python3 -m pytest tests/test_af.py -q
```

---

# Part D — Umbrella / Survey Papers

---

## Paper 27: Distinguished Kangaroo — Full Integrated Technical Report (Umbrella)

**Evidence tier:** All tiers  
**Suggested title:** *Distinguished Kangaroo, C-Theory, and ECDLP Reduction for Bitcoin Puzzle Recovery*

```
[Use Master Prompt above]

NOTE: A ~2,800-line draft already exists at papers/bitcoin_research_manuscript.md. Use this prompt to EXPAND into a full journal monograph (25,000+ words) or split into Parts A–C above.

ADD:
- Formal theorem statements where Tier I allows
- Expanded Appendix D (35 hypotheses) as standalone supplementary material
- Peer-review response readiness: limitations section per unsolved target (#135, #71, Block 1 w)

REPRODUCIBILITY:
python3 -m pytest -q  (376 tests)
python3 scripts/plot_ctheory_figures.py
```

---

## Paper 28: Evidence-Tier Cryptanalysis — Methodology for Open ECDLP Research

**Evidence tier:** Meta  
**Suggested title:** *Evidence Tiers in Open Cryptanalytic Research: A Falsification-First Methodology*

```
[Use Master Prompt above]

Synthesize across all methods:
- Tier I/II/III taxonomy (§1.5 of manuscript)
- Honest costing corrections (wrapped CT case study)
- 376 automated tests as scientific infrastructure
- GPU fleet manifests with BEC audit envelopes

AUDIENCE:
- Cryptographic engineering and open-science methodology

SOURCE:
Cross-cut papers/bitcoin_research_manuscript.md §15, Appendix D, CONTRIBUTING.md
```

---

# Quick Reference: Method → Paper # → Primary Test Command

| Method | Paper | Tier | Verify |
|--------|-------|------|--------|
| C-Theory 5-level decomposition | 1 | I | `pytest tests/test_ctheory_pipeline.py` |
| Anchor tower S₃–S₈ | 2 | I | `pytest tests/test_deeper_decomposition.py` |
| FUSED R₂ ensemble | 3 | II | `backtest_ctheory.py` |
| Feasible R₂ lattice | 4 | I/II | `backtest_deeper_decomposition.py` |
| Two-phase R₂ narrowing | 5 | II | `pytest tests/test_search_narrowing.py` |
| High-N D₁ ratio band | 6 | II | `pytest tests/test_d1_narrowing.py` |
| CLI fingerprint | 7 | I/III | `pytest tests/test_set_bits_analysis.py` |
| Relation Bundle | 8 | I | `pytest tests/test_bec_export.py` |
| BEC audit envelope | 9 | I | `pytest tests/test_bec_export.py` |
| ECDLP window ranking | 10 | II/III | `ecdlp_reduction_research.py` |
| Wrapped CT (falsified) | 11 | III | `backtest_phase3_space.py` |
| Strategic Δ₂ hints | 12 | II | `pytest tests/test_phase2_search.py` |
| Bit-flip hunt (#71) | 13 | III | `pytest tests/test_bit_flip_hunt.py` |
| Creator-method oracle | 14 | III | `analyze_creator_generator.py` |
| Hypothesis framework | 15 | Meta | `puzzle_research.py` |
| Cubic primitive layers | 16 | Design | `papers/cubic_primitive_layers.md` |
| Unified keyspace framework | 17 | Framework | `unified_keyspace_framework_algorithm.py` |
| Kangaroo pipeline integration | 18 | Eng. | `pytest tests/test_core.py` |
| Self-improving Shor loop | 19 | I | `pytest tests/test_loop.py` |
| BSGS + Rust order finding | 20 | I | `pytest tests/test_factor_fast.py` |
| Quantum resource model | 21 | I | `pytest tests/test_quantum.py` |
| NSV composition | 22 | I | `pytest tests/test_nsv.py` |
| Governance harness | 23 | I | `pytest tests/test_harness.py` |
| Executable graph spec | 24 | I | `pytest tests/test_graph_system.py` |
| Life map compilation | 25 | I | `pytest tests/test_life_map.py` |
| .af language | 26 | I | `pytest tests/test_af.py` |
| Umbrella technical report | 27 | All | `pytest -q` |
| Evidence-tier methodology | 28 | Meta | manuscript §1.5, §15 |

---

*Generated July 2026 from repository state. Re-run `python3 -m pytest -q` and backtest scripts before final submission to refresh metrics.*
