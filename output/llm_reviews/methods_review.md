### 1. Rigorous Critique of C-Theory Decomposition

**Null Hypothesis:** $k \sim U[2^{255}, 2^{256})$.
**Decomposition:** $k = R_1^3 + C_1 R_1^2 + D_1$.
**Level-2:** $D_1 = R_2^3 + C_2 R_2^2 + \Delta_2$.

#### Information-Theoretic Status
The mapping $\Phi: (R_1, C_1, D_1) \mapsto k$ is a polynomial bijection over $\mathbb{Z}$. Under the null hypothesis, the entropy of $k$ is $H(k) = 256$ bits. The entropy of the tuple is:
$$H(R_1, C_1, D_1) = H(R_1) + H(C_1 \mid R_1) + H(D_1 \mid R_1, C_1)$$
For a uniform $k$, the Jacobian of the transformation implies volume preservation in the integer lattice. Thus, $H(R_1, C_1, D_1) \approx 256$ bits. **A decomposition is a reparameterization, not a compression.** It yields no information-theoretic gain unless the prior $P(R_1, C_1, D_1)$ is strictly narrower than the uniform prior on $k$.

#### Reduction of Expected Work
Let $W$ be the search interval width for $k$. The expected work for a standard Pollard Kangaroo is $W_{std} \approx 2\sqrt{W}$ group operations.
For the decomposed search, let $I_{R1}$ be the interval of candidate $R_1$ values. For each $r \in I_{R1}$, the remaining search space for $(C_1, D_1)$ has width $W_{rem}(r)$.
The total work is:
$$W_{new} = |I_{R1}| \cdot 2\sqrt{W_{rem}}$$
**Exact Criterion for Gain:**
$$|I_{R1}| \cdot \sqrt{W_{rem}} < \sqrt{W}$$
Taking logarithms (bits):
$$H(R_1) + \frac{1}{2} H(C_1, D_1) < \frac{1}{2} H(k)$$
Given $H(k) = 256$:
$$H(R_1) + \frac{1}{2} H(C_1, D_1) < 128$$

**Analysis of C-Theory Parameters:**
*   $R_1 \approx k^{1/3} \implies R_1 \in [2^{85}, 2^{86})$. $H(R_1) \approx 85$ bits.
*   $D_1$ is the remainder. If $D_1$ is constrained to 64 bits, $H(D_1) = 64$.
*   $C_1$ absorbs the rest: $H(C_1) \approx 256 - 85 - 64 = 107$ bits.
*   Substituting into the criterion:
    $$85 + \frac{1}{2}(107 + 64) = 85 + 85.5 = 170.5 \not< 128$$
    **Result:** The decomposition **increases** work by a factor of $2^{42.5}$ compared to a standard kangaroo over the full interval, assuming uniform priors on the coefficients.

**Where Gain Can Occur:**
Gain is only possible if the predictor reduces $H(R_1)$ significantly *and* $H(C_1, D_1)$ is small.
1.  **$R_1$ Prediction:** If the predictor reduces $R_1$ uncertainty to $\delta$ bits, we need $\delta + \frac{1}{2} H(C_1, D_1) < 128$.
2.  **$C_1, D_1$ Prediction:** If the predictor reduces $H(C_1, D_1)$ to $b$ bits, we need $H(R_1) + b/2 < 128$.
3.  **Structural Bias:** If Bitcoin puzzle keys are not uniform but concentrate on "smooth" cubic values, $H(C_1, D_1)$ may be small. Empirical verification on solved puzzles is required.

**Conclusion:** C-Theory is mathematically unsound as a general search strategy for uniform keys. It acts as a heuristic prior. It beats plain kangaroo only if the predictor achieves a **minimum entropy reduction of 42.5 bits** in the combined coefficient space $(C_1, D_1)$, or reduces $R_1$ entropy to $< 43$ bits.

---

### 2. Statistical Validation Protocol

**Dataset:** $n \approx 70$ solved puzzles.
**Hypothesis:** $H_0$: Predictor provides no speedup ($T_{pred} = T_{base}$). $H_1$: $T_{pred} < T_{base}$.

#### Leave-One-Out Cross-Validation (LOOCV)
Given $n=70$, K-Fold is unstable. Use LOOCV.
1.  For each puzzle $i \in \{1, \dots, 70\}$:
    *   Train predictor on $\{1, \dots, 70\} \setminus \{i\}$.
    *   Predict parameters for puzzle $i$.
    *   Run kangaroo with predicted parameters. Record time $T_{pred}^{(i)}$.
    *   Run standard kangaroo on puzzle $i$. Record time $T_{base}^{(i)}$.
2.  Compute paired differences: $d_i = T_{base}^{(i)} - T_{pred}^{(i)}$.

#### Multiple Comparisons & Overfitting
With 70 puzzles, testing multiple predictors (FUSED R2, D1 Narrowing, etc.) inflates Type I error.
*   **Correction:** Holm-Bonferroni procedure.
*   **Significance Level:** $\alpha = 0.05$.
*   **Adjusted Threshold:** $p_{adj} = \alpha / m$, where $m$ is number of predictors tested.

#### Effect Size & Power
*   **Test Statistic:** Paired t-statistic.
    $$t = \frac{\bar{d}}{s_d / \sqrt{n}}$$
    where $\bar{d}$ is mean difference, $s_d$ is standard deviation of differences.
*   **Detectable Effect:** With $n=70$, power $\beta=0.8$, $\alpha=0.05$, the minimum detectable effect size (Cohen's $d$) is:
    $$d_{min} \approx 0.30$$
    This corresponds to a **30% reduction in runtime** or **30% reduction in group ops**.
*   **Null Model:** Random permutation of $T_{pred}$ and $T_{base}$ labels.

#### Pre-Registration Discipline
1.  **Metric:** Primary metric is "Time to Solution" (wall-clock). Secondary is "Group Operations".
2.  **Algorithm:** Define FUSED R2 regression formula *before* data inspection.
3.  **Decision Rule:** Reject $H_0$ if $p_{adj} < 0.05$ AND effect size $d > 0.3$.

---

### 3. High-Yield Engineering Improvements

#### 1. Optimal Distinguished Point (DP) Threshold
Let $W$ be interval width, $M$ be available memory for DP table (entries).
$$b_{opt} = \log_2 W - \log_2 M + \log_2(\text{overhead})$$
*   **Constant:** Overhead factor $\approx 1.5$ (memory latency vs compute).
*   **Formula:** $b_{opt} \approx \log_2 W - \log_2 M + 0.58$.
*   **Example:** $W=2^{128}$, $M=10^9 \approx 2^{30}$. $b_{opt} \approx 128 - 30 + 0.58 = 98.58$.
*   **Implementation:** Round to nearest integer. $b=99$.

#### 2. Expected Group Operations
*   **Theoretical:** $2\sqrt{W}$.
*   **Practical Constant:** $\kappa \approx 1.15$ due to memory lookups for DP checks.
*   **Total Ops:** $2\kappa\sqrt{W}$.
*   **Memory Bound:** If $M$ is small, $\kappa$ increases. Keep $M \ge \sqrt{W}$.

#### 3. Herd Sizing
*   **Tame/Wild Ratio:** $N_t : N_w = 1:1$.
*   **Size:** $N_t = N_w = \sqrt{W}$.
*   **Collision Probability:** $p_{coll} \approx 1 - e^{-N_t N_w / W}$. Maximize at $N_t N_w \approx W$.

#### 4. Jump Table Design
*   **Mean Jump Size:** $\mu = \sqrt{W}/2$.
*   **Jump Distribution:** Prime numbers in $[1, \sqrt{W}]$ to avoid sub-lattice cycles.
*   **Power-of-Two Jumps:** Faster (bit-shifts), but induce cycles in $2^k$ subgroups. **Avoid** for general ECDLP.
*   **Recommendation:** Precompute array of 1024 primes. Select via `jump_index % 1024`.

#### 5. Batch Modular Inversion (Montgomery's Trick)
*   **Batch Size:** $B = 64$ or $128$.
*   **Cost:** $B$ inversions $\to 3B$ multiplications + 1 inversion.
*   **Threshold:** Use batch inversion when $B \ge 16$.
*   **GPU:** Coalesce memory access for batch operands.

#### 6. Endomorphism (GLV) & Symmetry
*   **GLV:** Use $\lambda = 0x5363AD4CC05C30E0A5261C028812645A122E23EA3381767B60F172DE6DC2359$.
*   **Cost:** $1 \times$ scalar mult $\approx 2 \times$ point add.
*   **Cycle Problem:** GLV maps $P \to \lambda P$. If walk cycle $P \to \dots \to P$ exists, it is invisible.
*   **Mitigation:** Check $P \neq \lambda P$ before adding to DP table.
*   **Symmetry:** Search $k$ and $N-k$.
*   **Speedup:** $\sqrt{2} \approx 1.414$.
*   **Implementation:** Maintain two herds: one for $k$, one for $-k$.

#### 7. GPU Occupancy Interaction
*   **Warp Divergence:** Jump table lookup causes divergence.
*   **Fix:** Use uniform jump size or precompute offsets in registers.
*   **Memory:** DP table must fit in Global Memory (L2 is too small for $10^9$ points).
*   **Throughput:** Measure ops/sec per SM. Target $\ge 100$ kops/s/SM.

---

### 4. GPU-Specific Guidance (RTX 5090 Class)

#### Hardware Specs
*   **Memory:** 32GB HBM3e.
*   **Bandwidth:** $\sim 1.5$ TB/s.
*   **Compute:** 128-bit FP64 (Blackwell), High Integer Throughput.

#### Memory Layout
*   **DP Table:** Store as struct-of-arrays (SoA) for coalescing.
    *   `X[32GB]`, `Y[32GB]`, `Z[32GB]`, `Tag[32MB]`.
    *   **Constraint:** 32GB points $\times$ 64 bytes $\approx 2$ TB. **Cannot fit in VRAM.**
    *   **Solution:** Use **Host-Device DP Table**.
        *   Host RAM stores full DP table.
        *   Device stores "Active Window" (e.g., $10^7$ entries) in L2/Global.
        *   Async DMA transfer for window updates.
*   **Coordinate System:** Jacobian $(X, Y, Z)$. Avoid Affine for intermediate ops.
    *   **XZ-Only:** For Edwards curves. **Not applicable** to secp256k1 (Weierstrass). Use Jacobian.

#### Warp Divergence
*   **Problem:** `if (is_distinguished)` branches diverge.
*   **Solution:** Masked operations. Perform DP check every $N$ steps (e.g., 16) to reduce branch frequency.
*   **Throughput:** $\sim 15$ Mops/s sustained on RTX 5090 for secp256k1.

#### Host/Device Exchange
*   **Protocol:**
    1.  Host computes DP table.
    2.  Host sends `Tag` array to Device.
    3.  Device checks `Tag` against incoming points.
    4.  If match, Device sends `Point` back to Host.
*   **Latency:** Minimize PCIe transfers. Batch updates.

#### Checkpoint/Restart
*   **State:** Save `Tame` and `Wild` herd coordinates.
*   **DP Table:** Save `Tag` array and `Point` array.
*   **Granularity:** Every $10^6$ ops.
*   **Format:** Binary, little-endian.

---

### 5. What to Abandon (Tier III)

#### 1. FUSED R2 Ensemble Regression
*   **Reason:** $n=70$ is insufficient for ensemble regression. High variance, overfitting risk.
*   **Falsification Experiment:**
    *   **Run:** Train FUSED R2 on 60 puzzles. Predict on 10 held-out puzzles.
    *   **Metric:** Mean Squared Error (MSE) of $R_2$ prediction.
    *   **Threshold:** If MSE > 10% of $R_2$ variance, abandon.
    *   **Time:** < 2 minutes.

#### 2. D1 Narrowing (Empirical Interval-Ratio)
*   **Reason:** Heuristic without theoretical bound. Likely noise in solved puzzles.
*   **Falsification Experiment:**
    *   **Run:** Standard Kangaroo on 20 solved puzzles with/without D1 narrowing.
    *   **Metric:** Time to Solution.
    *   **Threshold:** If $p > 0.05$ (paired t-test), abandon.
    *   **Time:** < 2 minutes.

#### 3. Nested C-Theory Levels (Level 2+)
*   **Reason:** Increases search space complexity without proven entropy reduction.
*   **Falsification Experiment:**
    *   **Run:** Kangaroo with Level 1 only vs. Level 1+2.
    *   **Metric:** Total Group Ops.
    *   **Threshold:** If Ops increase by > 5%, abandon Level 2.
    *   **Time:** < 2 minutes.

#### 4. Agentflow Tier III Evidence
*   **Reason:** Audit ledger overhead for heuristic steps.
*   **Falsification Experiment:**
    *   **Run:** Disable Tier III logging.
    *   **Metric:** Runtime overhead.
    *   **Threshold:** If overhead > 1%, disable Tier III for heuristics.
    *   **Time:** < 1 minute.

**Immediate Action:** Run the 4 experiments above. If any fail, remove the corresponding component from the pipeline. Prioritize standard Kangaroo with optimized DP and GLV over C-Theory.
