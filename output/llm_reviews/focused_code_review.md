1. **Blocker: Rust distance interpretation bug**  
   - **File:** `rust/kangaroo_fast/src/lib.rs`  
   - **Line:** `distance_from_words` function (around line 115)  
   - **Issue:** `U256::from_words([value.3, value.2, value.1, value.0])` treats the first element as LSB, but Python sends distances in big-endian order (MSB first). This corrupts distance values in the native herd.  
   - **Fix:** Change to `U256::from_words([value.0, value.1, value.2, value.3])` to match Python's big-endian layout.

2. **High: Floating-point cubic root in C-Theory decomposition**  
   - **File:** `kangaroo_solver/ctheory.py`  
   - **Lines:** `decompose_level1` (line ~395) and `decompose_level2` (line ~410)  
   - **Issue:** Uses `int(k ** (1/3))` and `int(r1 ** (1/3))`, which can be off by one for large 256-bit integers due to floating-point precision limits. This breaks the cubic hierarchy.  
   - **Fix:** Replace both with the existing `int_cbrt` function (already used for levels 3–5) to ensure exact integer cubic roots.

3. **Medium: Tame kangaroo herd size may be excessive for large widths**  
   - **File:** `kangaroo_solver/kangaroo.py`  
   - **Lines:** `_kangaroo_count` (line ~115) and `pollard_kangaroo_fast` (line ~135)  
   - **Issue:** For very large intervals (e.g., width ≈ 2^128), `_kangaroo_count` returns 128, leading to 128 × 150M tame steps in the worst case (≈19B operations) even on CPU.  
   - **Fix:** Cap `tame_kangaroos` more aggressively based on `max_wild_steps` or use a fixed maximum (e.g., 32) for CPU runs.

4. **Medium: Distinguished point check may be inefficient for large dp_bits**  
   - **File:** `rust/kangaroo_fast/src/lib.rs`  
   - **Lines:** `step` method (line ~150)  
   - **Issue:** The condition `dp_bits <= 64` is always true for valid `dp_bits` (≤32), but the shift `(raw_words[3] >> (64 - dp_bits as u32))` can be optimized by precomputing the mask.  
   - **Fix:** Precompute a mask `(1 << dp_bits) - 1` and check `(raw_words[3] & mask) == 0` for faster evaluation.

5. **Medium: `fused_r2` may include outdated or noisy gap predictors**  
   - **File:** `kangaroo_solver/ctheory.py`  
   - **Lines:** `fused_r2` function (line ~330)  
   - **Issue:** The default weighting includes all gap predictors up to `max_gap = (n-1)//2`, which can introduce noise from distant puzzles.  
   - **Fix:** Limit the maximum gap to a fixed window (e.g., 15) or apply a decay weight to older gaps.

6. **Medium: `d1_histogram_prior` cache may become stale after puzzle DB updates**  
   - **File:** `kangaroo_solver/pwsk_budget.py`  
   - **Lines:** `_cached_d1_histogram_prior` (line ~50)  
   - **Issue:** The `lru_cache` does not automatically clear when the underlying puzzle database changes.  
   - **Fix:** Add a `clear_d1_histogram_cache` function (already exists) and ensure it's called before re-running analyses after DB updates.

7. **Medium: `phase3_mode` logic may misclassify some R1 values**  
   - **File:** `kangaroo_solver/ctheory.py`  
   - **Lines:** `phase3_mode` function (line ~500)  
   - **Issue:** The condition `if l2.bit_length() <= 42 and span >= l2` may not correctly identify when wrapped CT is cheaper than direct D1 kangaroo for edge cases.  
   - **Fix:** Refactor to use explicit cost comparison: `if kangaroo_ops(math.log2(span)) < kangaroo_ops(math.log2(l2))` and consider address-check costs.

8. **Medium: `wrapped_ewrap_covers` may be slow for large windows**  
   - **File:** `backtest_phase3_space.py`  
   - **Lines:** `wrapped_ewrap_covers` function (line ~50)  
   - **Issue:** Brute-force search over `r` in `[R1-W, R1+W]` can be expensive when `W` is large (e.g., 50,000).  
   - **Fix:** Use mathematical bounds to narrow the search range for `r` based on `ewrap` constraints.

9. **Medium: `export_ctheory_gpu_d1.py` may produce duplicate config filenames**  
   - **File:** `export_ctheory_gpu_d1.py`  
   - **Lines:** `name` construction (line ~130)  
   - **Issue:** The filename includes `cfg_idx` but also `r2` and `c1`; if two slots share the same `r2` and `c1` but different `delta2`, they may collide when `d1_phase` is the same.  
   - **Fix:** Include `delta2` or `id` in the filename to guarantee uniqueness.

10. **Medium: `runpod/deploy_p140_max_gpu.sh` may fail if RunPod API returns unexpected JSON**  
    - **File:** `runpod/deploy_p140_max_gpu.sh`  
    - **Lines:** `create_pod` function (line ~80)  
    - **Issue:** Uses `jq -r '.id'` without error handling; if the API response lacks an `id` field, the script will break.  
    - **Fix:** Add `jq -r '.id // empty'` and check for empty output before proceeding.

**Prioritization:**  
- **Blocker:** Issue #1 (Rust distance bug) – directly corrupts results.  
- **High:** Issue #2 (floating-point cbrt) – breaks C-Theory decomposition.  
- **Medium:** Issues #3–10 – performance, robustness, or correctness improvements.
