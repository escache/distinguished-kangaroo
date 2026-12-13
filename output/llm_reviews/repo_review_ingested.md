# Technical Design Review: escache/distinguished-kangaroo

## 1. C-Theory Decomposition: Information-Theoretic Critique

### 1.1 The decomposition is a bijective reparameterization, not a compression

The cubic decomposition  
\[
k = R_1^3 + C_1 R_1^2 + D_1,\qquad C_1\in\{0,1,2\},\; D_1\in[0,R_1^2)
\]  
is a **deterministic bijection** between \(k\in\mathbb{Z}^+\) and the triple \((R_1,C_1,D_1)\). Under the null hypothesis that puzzle keys are uniformly distributed over \([2^{n-1},2^n)\), the entropy of \(k\) is exactly \(n\) bits. The decomposition itself carries **zero** information-theoretic compression; it merely changes the coordinate system.

### 1.2 Where speedup can arise

A speedup is possible **only if** the parameters \((R_1,C_1,D_1)\) are **not uniformly distributed** across the key space, and a predictor can exploit that non-uniformity. The C-Theory pipeline attempts this by:

1. Predicting \(R_2\) (the level‑2 anchor) from the puzzle number \(N\).
2. Enumerating \((C_2,\Delta_2)\) for each candidate \(R_2\), yielding candidate \(R_1\) values.
3. Running a Pollard kangaroo on the corresponding \(D_1\) interval.

The total work is dominated by the sum over all slots of \(\sqrt{W_{D_1}}\), where \(W_{D_1}\) is the effective width of the \(D_1\) interval.

### 1.3 Exact criterion for beating plain kangaroo

Let:
- \(W_{\text{plain}} = 2.08 \cdot 2^{(n-1)/2}\) (expected group ops for a full‑interval kangaroo).
- \(M\) = number of candidate \(R_2\) values from the predictor.
- \(R_2 \approx 2^{(n-1)/9}\) (from the anchor tower).
- \(R_1 \approx R_2^3 \approx 2^{(n-1)/3}\).
- \(B\) = narrowing factor for the \(D_1\) interval (e.g., \(B=4\) means the interval is \(1/4\) of the full \(R_1^2\)).
- Number of slots per candidate \(R_2\): \(3 \times 3 \times R_2^2 = 9R_2^2\) (three values of \(C_2\), three of \(C_1\), and \(R_2^2\) values of \(\Delta_2\)).

If each slot runs an independent kangaroo on its \(D_1\) interval, the total work is:
\[
W_{\text{ct}} \approx M \cdot 9R_2^2 \cdot 2.08 \cdot \sqrt{\frac{R_1^2}{B}}
= M \cdot 9R_2^2 \cdot 2.08 \cdot \frac{R_1}{\sqrt{B}}.
\]

Substituting \(R_2 \approx 2^{(n-1)/9}\) and \(R_1 \approx 2^{(n-1)/3}\):
\[
W_{\text{ct}} \approx M \cdot 9 \cdot 2^{2(n-1)/9} \cdot 2.08 \cdot 2^{(n-1)/3} \cdot B^{-1/2}
= M \cdot 18.72 \cdot 2^{4(n-1)/9} \cdot B^{-1/2}.
\]

The condition \(W_{\text{ct}} < W_{\text{plain}}\) becomes:
\[
M \cdot 18.72 \cdot 2^{4(n-1)/9} \cdot B^{-1/2} < 2.08 \cdot 2^{(n-1)/2}
\]
\[
\Longrightarrow \quad M < \frac{1}{9} \sqrt{B} \cdot 2^{(n-1)/18}.
\]

For **puzzle #140** (\(n=140\)):
\[
2^{(139)/18} \approx 2^{7.72} \approx 210,
\]
so
\[
M < \frac{210}{9} \sqrt{B} \approx 23.3 \sqrt{B}.
\]

Even with **no \(D_1\) narrowing** (\(B=1\)), the predictor must deliver **fewer than ~23 candidate \(R_2\) values**. With a modest narrowing factor \(B=4\), the bound relaxes to **~46 candidates**. The current `r2_search_window` with a ±2% window around the FUSED \(R_2\) yields roughly **880 candidates** for #140, which is **an order of magnitude too large**.

### 1.4 Wrapped CT as a potential escape

The Wrapped CT approach clusters multiple \((R_1,C_1)\) pairs into a single kangaroo over a wrapped span. This reduces the effective number of slots from \(M \cdot 9R_2^2\) to the number of clusters \(M_{\text{clusters}}\). The criterion then becomes:
\[
M_{\text{clusters}} < \frac{1}{9} \sqrt{B} \cdot 2^{(n-1)/18}.
\]

However, the backtest (`backtest_phase3_space.py`) shows that for \(N \ge 85\), the required window \(W\) to cover the true \(D_1\) cluster grows to **>1.5 million**, making the wrapped approach **impractical** because the tame‑table setup cost scales as \(O(W)\).

### 1.5 Conclusion on C-Theory

- **Tier I** (anchor tower, cubic decomposition) is mathematically sound.
- **Tier II** (FUSED \(R_2\) predictor, D1 ratio band) is **marginal** for high‑\(N\) puzzles. The required candidate set size is too small given the current windowing strategy.
- **Tier III** (Wrapped CT for high‑\(N\)) is **falsified** by the backtest: it cannot match the true \(D_1\) cluster at any reasonable window size.

---

## 2. Statistical Validation Protocol

With only ~70 solved puzzles, any predictor must be validated with extreme care to avoid overfitting.

### 2.1 Leave‑one‑out (LOO) cross‑validation

For each puzzle \(N_i\) in the solved set:
1. **Hold out** the private key of \(N_i\).
2. **Train** the predictor on the remaining 69 puzzles.
3. **Evaluate** the prediction error on \(N_i\).

The primary metric is the **work reduction factor**:
\[
\text{RF}(N_i) = \frac{W_{\text{plain}}(N_i)}{W_{\text{ct}}(N_i)},
\]
where \(W_{\text{ct}}(N_i)\) is computed by running the full C-Theory pipeline with the known private key (i.e., using the true decomposition to measure actual work).

### 2.2 Multiple‑comparisons correction

If you test \(K\) different predictors (e.g., FUSED \(R_2\), D1 ratio band, trailing metadata), apply **Bonferroni correction**: require \(p < \alpha/K\) for significance. For \(\alpha=0.05\) and \(K=5\), the threshold is \(0.01\).

### 2.3 Overfitting hazards

- **Hyperparameter tuning** on the same 70 puzzles inflates apparent performance. Use a **nested cross‑validation** loop: an inner loop for tuning, an outer LOO loop for evaluation.
- **Data leakage**: Ensure that any metadata (e.g., trailing bits) used in the predictor is **not** derived from the held‑out puzzle’s private key.

### 2.4 Detectable effect size

With \(n=70\), the standard error of the mean RF is \(\sigma/\sqrt{70}\). To detect a **moderate effect** (Cohen’s \(d=0.5\)) with 80% power at \(\alpha=0.05\), the required sample size is about **64**—so 70 is just enough. However, if the true effect is smaller (e.g., \(d=0.3\)), the power drops to ~40%.

### 2.5 Null model and test statistic

- **Null hypothesis \(H_0\)**: The predictor provides no reduction in work; median \(\text{RF}=1\).
- **Test statistic**: Wilcoxon signed‑rank test on the LOO RF values (non‑parametric, robust to outliers).
- **Decision threshold**: Reject \(H_0\) if \(p < 0.01\) (Bonferroni‑adjusted).

### 2.6 Pre‑registration discipline

Before running the backtest, publicly register:
- The exact predictor formula (e.g., `fused_r2` with specific weights).
- The primary metric (e.g., median RF).
- The significance threshold.

This prevents “p‑hacking” by trying multiple variants until one looks good.

---

## 3. Engineering Improvements to the Kangaroo Implementation

Ranked by expected speedup (local backtests on solved puzzles).

### 3.1 Optimal distinguished‑point (DP) threshold

The optimal DP bits \(d\) balance memory and speed:
\[
d \approx \frac{256 + \log_2 W}{3},
\]
where \(W\) is the interval width. For \(W=2^{139}\), \(d \approx 131.7\). The current `optimal_dp_bits(width)` function should be verified against this formula. **Action**: Replace with the exact formula and benchmark.

### 3.2 Jump‑table design

The current jump table uses fixed power‑of‑two jumps up to \(2^{31}\). For interval widths \(W \approx 2^{139}\), the optimal jump size is \(\sqrt{W} \approx 2^{69.5}\). **Fixed small jumps cause excessive steps and cycles.**

**Recommendation**: Scale the jump table to the interval width. Use jumps of size \(2^{\lfloor \log_2 \sqrt{W} \rfloor - i}\) for \(i=0,\dots,31\). This ensures the average jump is near \(\sqrt{W}\).

### 3.3 Tame/wild herd sizing

The current `_kangaroo_count(width)` scales as \(\sqrt{W}/4096\). For \(W=2^{139}\), this gives ~\(2^{60}/4096 = 2^{48}\) tame kangaroos, which is **impossible** to store. The code likely caps this value. **Action**: Use a fixed tame herd size (e.g., 64–128) and rely on GPU parallelism. The wild herd should be similar.

### 3.4 Cycle detection and useless walk pruning

The current implementation only breaks on point‑at‑infinity. **Cycles are not detected**, leading to wasted work. Implement **Brent’s cycle‑detection** or maintain a small hash of recent DPs to abort walks that revisit the same region.

### 3.5 Endomorphism (GLV) and negation map

- **Negation map** is already used (`use_negation=True`), giving a \(\sqrt{2}\) speedup by halving the effective search space.
- **GLV endomorphism** can provide an additional \(\sqrt{2}\) speedup if implemented in the native backend. The Rust `kangaroo_fast` crate should be checked for GLV support. If absent, add it.

### 3.6 Batch modular inversion

Not needed for kangaroo (only point additions). Skip.

### 3.7 GPU occupancy and memory layout

- **Tame table**: Store as a sorted array of `(x_key, distance)` in GPU global memory. Use binary search for lookups.
- **Coordinate representation**: Use **affine coordinates** (x, y) for simplicity and memory efficiency.
- **Warp divergence**: Mask inactive lanes during DP checks using warp‑level primitives.
- **Throughput**: Measure **group ops/sec/GPU** with a micro‑benchmark. Expect ~10–20 k group ops/sec/thread on RTX 5090.
- **Host/device exchange**: Use pinned host memory and async copies for the tame table.
- **Checkpoint/restart**: Save the tame table and each kangaroo’s state (position, distance) to NVMe every \(10^6\) steps.

---

## 4. GPU‑Specific Guidance for RTX 5090

### 4.1 Memory layout

- **Tame table**: Allocate ~16 GB of VRAM. Store as two contiguous arrays: `uint64_t x_keys[2^24]`, `uint32_t distances[2^24]`. Sort by `x_key`.
- **Jump tables**: Store in constant memory (read‑only, cached).
- **Per‑thread state**: Keep in registers.

### 4.2 Coordinate representation

Use **affine coordinates** \((x, y)\). The field arithmetic for secp256k1 can be implemented with Montgomery multiplication. Avoid Jacobian coordinates to reduce memory traffic.

### 4.3 Warp divergence

The DP check `if ((x >> (256 - dp_bits)) == 0)` is branch‑heavy. Use **masking**:
```cuda
uint32_t mask = __activemask();
if ((x >> (256 - dp_bits)) == 0) {
    // store DP
}
```
This keeps all lanes in the warp active.

### 4.4 Throughput expectations

- **Point addition**: ~15 µs on a single GPU thread.
- **Throughput**: ~65 k additions/sec/thread.
- **GPU aggregate**: With 128 threads per block and 100 blocks, ~800 M additions/sec/GPU.

### 4.5 Host/device DP exchange

- Build the tame table on the host, then copy to device using `cudaMemcpyAsync` with pinned memory.
- For incremental updates, use **stream‑ordered copies** to overlap with computation.

### 4.6 Checkpoint/restart semantics

- Every \(10^6\) wild steps, write the current state of all wild herds to a binary file.
- Include a **hash chain** of the state for integrity.
- On restart, read the state and resume.

---

## 5. What to Abandon (Tier III Candidates)

### 5.1 Wrapped CT for high‑\(N\) puzzles

**Why**: The backtest (`backtest_phase3_space.py`) shows that for \(N \ge 85\), the required window \(W\) to cover the true \(D_1\) cluster exceeds 1.5 million, making the tame‑table setup cost prohibitive.

**Falsification experiment**: Run `backtest_phase3_space.py --min-n 85 --live` on a single high‑\(N\) solved puzzle. If the live wrapped kangaroo fails to find the key within 2 minutes, the method is falsified for that tier.

### 5.2 D1 narrowing based on a ratio band from six neighbors

**Why**: The band `HIGH_N_D1_RATIO_MIN/MAX` is derived from only six solved puzzles (#105–#130). This is a tiny sample; the band is likely overfitted.

**Falsification experiment**: Perform a **leave‑one‑out** test on the six calibration puzzles. Remove one, recompute the band, and check if the held‑out puzzle’s true \(D_1/R_1^2\) falls inside. If it falls outside for more than one puzzle, the band is unreliable.

### 5.3 FUSED \(R_2\) predictor with a ±2% window

**Why**: The window yields ~880 candidates for #140, far above the required ~23–46 candidates. The predictor does not provide enough information to beat plain kangaroo.

**Falsification experiment**: Run `predict_ctheory_puzzle140.py` and count the number of \(R_2\) candidates in the window. Compare to the bound \(M < 23.3\sqrt{B}\). If the count exceeds the bound, the predictor is insufficient.

### 5.4 CUDA modules (herd_step, d1_search)

**Why**: The CUDA code is stubbed (`return -1`). They are not used; the Rust backend is the default. Until real kernels are written, these modules are dead weight.

**Falsification experiment**: Compile the project with `-DCUDA=ON` and run a benchmark. If the CUDA paths are never hit (check logs), they are non‑functional.

### 5.5 Agentflow governance overhead for crypto performance

**Why**: The agentflow framework is a **control plane**, not a cryptographic accelerator. It adds logging and audit overhead but does not reduce the ECDLP work. It may be useful for compliance, but it is **Tier II** at best for raw speed.

**Falsification experiment**: Run the same kangaroo job with and without agentflow persistence. Measure the difference in wall‑clock time. If the overhead exceeds 5%, consider disabling it for high‑performance hunts.

---

## Final Verdict

The C-Theory decomposition is a **mathematically elegant reparameterization**, but its practical value hinges on predictors that can narrow the search space drastically. The current FUSED \(R_2\) window and D1 ratio band **do not meet the stringent information‑theoretic bounds** for puzzles beyond #135. The Wrapped CT approach is **falsified for high‑\(N\)**.

**Immediate actions**:
1. Replace the jump table with width‑scaled jumps.
2. Implement cycle detection.
3. Tighten the \(R_2\) candidate window to <50 candidates (e.g., via a more accurate predictor or by using trailing metadata more aggressively).
4. Abandon Wrapped CT for \(N \ge 105\).
5. Validate all predictors with a rigorous LOO protocol and pre‑registration.

Without these changes, the pipeline will likely be **slower than a well‑tuned plain kangaroo** on future Bitcoin puzzles.
