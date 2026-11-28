# Engineering Backlog: escache/distinguished-kangaroo

## Consolidated Findings & Conflicts
*   **Rust Endianness:** Initial reviews flagged `distance_from_words` as a bug. **Validation confirms it is CORRECT** (Python sends big-endian, Rust `from_words` expects little-endian, code reverses correctly). **Do not fix.**
*   **C-Theory Viability:** Mathematical reviews indicate Tier III (Wrapped CT) is falsified for high N. Tier II (FUSED R2) is marginal. **Priority:** Validate predictors before hunting.
*   **CUDA:** Kernels are stubs. **Priority:** Implement or disable to avoid confusion.

## Prioritized Backlog (20 Items)

### P0: Critical Correctness & Strategy
1.  **Fix Floating-Point Cubic Root in Decomposition**
    *   **Files:** `kangaroo_solver/ctheory.py`
    *   **Criterion:** `decompose_level1` and `decompose_level2` use `int_cbrt` instead of `int(k**(1/3))`. Verified against known keys.
    *   **Effort:** Small
2.  **Implement C-Theory Validation Pipeline**
    *   **Files:** `tests/`, `kangaroo_solver/`
    *   **Criterion:** Automated LOO backtests for FUSED R2, D1 Narrowing, Delta2 Hints. Pipeline halts hunt if predictors fail threshold (e.g., R2 error > 5%).
    *   **Effort:** Medium
3.  **Implement CUDA Kernels (Herd Step & D1 Search)**
    *   **Files:** `cuda/ctheory_modules/`
    *   **Criterion:** `herd_step_launch` and `d1_search_run` return valid throughput > 0. Benchmark shows GPU utilization.
    *   **Effort:** Large
4.  **Scale Jump Table to Interval Width**
    *   **Files:** `kangaroo_solver/kangaroo.py`, `rust/kangaroo_fast/src/lib.rs`
    *   **Criterion:** Jump sizes scale with `sqrt(W)`. Benchmarks show reduced steps for width > 2^100.
    *   **Effort:** Medium

### P1: High Impact Performance
5.  **Cap Tame Herd Size for CPU Runs**
    *   **Files:** `kangaroo_solver/kangaroo.py`
    *   **Criterion:** `tame_kangaroos` capped at 32 for CPU. Memory usage stays within bounds for width 2^128.
    *   **Effort:** Small
6.  **Limit Fused R2 Gap Window**
    *   **Files:** `kangaroo_solver/ctheory.py`
    *   **Criterion:** `fused_r2` limits `max_gap` to 15. Noise reduction verified via backtest.
    *   **Effort:** Small
7.  **Refactor Phase3 Mode Logic**
    *   **Files:** `kangaroo_solver/ctheory.py`
    *   **Criterion:** `phase3_mode` uses explicit cost comparison (`kangaroo_ops`) instead of bit-length heuristics.
    *   **Effort:** Small
8.  **Implement Cycle Detection**
    *   **Files:** `kangaroo_solver/kangaroo.py`, `rust/kangaroo_fast/src/lib.rs`
    *   **Criterion:** Walks abort on cycle (Brent's or hash). Benchmarks show reduced wasted steps.
    *   **Effort:** Medium
9.  **Add GLV Endomorphism to Rust**
    *   **Files:** `rust/kangaroo_fast/src/lib.rs`
    *   **Criterion:** Point addition uses GLV. Throughput increases by ~1.4x compared to non-GLV baseline.
    *   **Effort:** Medium

### P2: Robustness & Optimization
10. **Fix Filename Collision in Export**
    *   **Files:** `export_ctheory_gpu_d1.py`
    *   **Criterion:** Filenames include `delta2` or unique ID. No duplicates in generated config files.
    *   **Effort:** Small
11. **Add Robustness to RunPod Deploy Script**
    *   **Files:** `runpod/deploy_p140_max_gpu.sh`
    *   **Criterion:** Script handles missing JSON fields gracefully. Fails safely if `id` is absent.
    *   **Effort:** Small
12. **Ensure D1 Histogram Cache Clears**
    *   **Files:** `kangaroo_solver/pwsk_budget.py`
    *   **Criterion:** `clear_d1_histogram_cache` called before re-running analyses after DB updates.
    *   **Effort:** Small
13. **Optimize Wrapped Ewrap Covers**
    *   **Files:** `backtest_phase3_space.py`
    *   **Criterion:** Search range narrowed using mathematical bounds. Runtime reduced for large windows.
    *   **Effort:** Medium
14. **Add DP Check Micro-Optimization**
    *   **Files:** `rust/kangaroo_fast/src/lib.rs`
    *   **Criterion:** Precompute mask for DP check. Micro-benchmark shows reduced instruction count.
    *   **Effort:** Small

### P3: Testing & Documentation
15. **Add PWSK Prior Backtest**
    *   **Files:** `kangaroo_solver/pwsk_budget.py`
    *   **Criterion:** `pwsk_prior_backtest` function validates true slot weight vs random.
    *   **Effort:** Medium
16. **Update GPU Playbook for RTX 5090**
    *   **Files:** `vultr/GPU_PLAYBOOK.md`, `GPU_ANCHOR_QUICKSTART.md`
    *   **Criterion:** Performance specs updated to reflect RTX 5090 capabilities vs 4090.
    *   **Effort:** Small
17. **Document C-Theory Information-Theoretic Limits**
    *   **Files:** `docs/`
    *   **Criterion:** README/Docs explain entropy bounds and when C-Theory is expected to fail.
    *   **Effort:** Small
18. **Create Standardized LOO Validation Protocol**
    *   **Files:** `tests/`
    *   **Criterion:** Reusable test harness for all predictors using LOO cross-validation.
    *   **Effort:** Medium
19. **Add Agentflow Overhead Benchmark**
    *   **Files:** `agentflow/`
    *   **Criterion:** Measure runtime overhead of Agentflow. Disable if > 5%.
    *   **Effort:** Small
20. **Add R2 Prediction Backtest**
    *   **Files:** `kangaroo_solver/ctheory.py`
    *   **Criterion:** `r2_prediction_backtest` function validates FUSED R2 vs LinReg.
    *   **Effort:** Medium

## Do Not Do List (Unsupported or Waste of Time)
1.  **Do Not Fix Rust Endianness:** The current `distance_from_words` implementation is correct. Reversing it again will corrupt data.
2.  **Do Not Use Wrapped CT for N ≥ 105:** Backtests falsify this approach for high-N puzzles due to excessive window sizes.
3.  **Do Not Trust FUSED R2 ±2% Window:** Yields ~880 candidates for #140, far exceeding the required ~23–46 candidates for speedup.
4.  **Do Not Rely on D1 Narrowing from 6 Neighbors:** Sample size too small; high risk of overfitting.
5.  **Do Not Implement Nested C-Theory Levels (Level 2+):** Increases complexity without proven entropy reduction.
6.  **Do Not Use Agentflow for Crypto Performance:** It is a control plane; disable for raw hunt speed if overhead > 5%.
