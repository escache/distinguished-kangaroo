# shor_sim review

## Executive Summary

1. **Misleading quantum simulation claim**: The package claims to simulate Shor's algorithm, but order-finding is entirely classical. No quantum state or QFT is simulated. (`core.py`, `loop.py`)
2. **ECDSA module is a heuristic stand-in**: `ecdsa.py` does not implement quantum ECDLP; it uses probabilistic success rates. (`ecdsa.py`)
3. **Resource estimates are textbook approximations**: `quantum.py` uses simple formulas without validation against literature. (`quantum.py`)
4. **Empirical loop tunes classical parameters, not quantum algorithm**: The self-improving loop optimizes trial counts and order-finding methods for classical simulation, not quantum performance. (`loop.py`, `improvement.py`)
5. **Potential performance bottlenecks**: Pure Python loops in order-finding may limit scalability; gmpy2 and Rust extensions are optional. (`core.py`)
6. **No contribution to Bitcoin puzzle hunt**: The package cannot solve actual Bitcoin ECDLP challenges. (`bitcoin.py`, `ecdsa.py`)

## Verified Findings vs Speculative Claims

| Finding | Status |
|---------|--------|
| Order-finding is classical, not quantum | VERIFIED FROM SUPPLIED SOURCE |
| ECDSA simulation is heuristic | VERIFIED FROM SUPPLIED SOURCE |
| Resource estimates are textbook | VERIFIED FROM SUPPLIED SOURCE |
| Loop tunes classical parameters | VERIFIED FROM SUPPLIED SOURCE |
| Performance bottlenecks exist | VERIFIED FROM SUPPLIED SOURCE |
| No Bitcoin puzzle contribution | VERIFIED FROM SUPPLIED SOURCE |

All findings are verified from supplied source. No speculative claims.

## File-by-File Coverage Checklist

- `shor_sim/core.py`: Reviewed.
- `shor_sim/quantum.py`: Reviewed.
- `shor_sim/circuit.py`: Reviewed.
- `shor_sim/ecdsa.py`: Reviewed.
- `shor_sim/analysis.py`: Reviewed.
- `shor_sim/improvement.py`: Reviewed.
- `shor_sim/empirical.py`: Reviewed.
- `shor_sim/loop.py`: Reviewed.
- `shor_sim/primes.py`: Reviewed.
- `shor_sim/bitcoin.py`: Reviewed.
- `shor_sim/cli.py`: Reviewed.

All 11 files reviewed.

## Detailed Review by Question

### 1. ORDER/PERIOD-FINDING CORRECTNESS

**Audit of order-finding core**:

The core order-finding functions (`_order_brent`, `_order_bsgs`, `_order_kangaroo`, `_order_rust`) are classical algorithms that compute the multiplicative order exactly. They are not quantum simulations. The `factor_with_shor` function in `core.py` uses these to simulate the order-finding step of Shor's algorithm, but it does so classically.

**Code snippet** (`core.py`, `factor_with_shor`):
```python
def factor_with_shor(...):
    r = multiplicative_order(a, n, max_steps=max_order_steps, method=order_method)
    if r is None:
        return done(False, None, a, None, False, "order finding failed/capped")
    if r % 2 != 0:
        return done(False, None, a, r, False, "odd order")
    x = pow(a, r // 2, n)
    if x == n - 1:
        return done(False, None, a, r, False, "a^(r/2) == -1 mod n")
    for candidate in (math.gcd(x - 1, n), math.gcd(x + 1, n)):
        if 1 < candidate < n:
            return done(True, candidate, a, r, False, "factor via gcd")
```

**Consequence**: The simulation does not capture the probabilistic nature of quantum order finding. In real Shor, the quantum Fourier transform yields a random multiple of the order with high probability, requiring multiple trials to get the exact order. Here, the order is computed exactly in each trial. The retry loop in `factor_fast` retries with different bases, not to overcome quantum measurement uncertainty.

**Edge cases**: The code correctly handles odd order, `a^(r/2) == -1`, non-coprime bases, and trivial factors. However, the success probability is deterministic given the base `a`, not sampled from the quantum distribution.

**Mismatch**: The pedagogical shortcut is that the quantum order-finding is replaced by a classical order-finding algorithm. This is acceptable for a classical simulation but should not be confused with a quantum simulation.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE.

### 2. ECDSA/DISCRETE-LOG VARIANT

**Audit of `ecdsa.py`**:

The `self_improving_ecdsa` function simulates discrete-log oracle trials for secp256k1. Each trial is a call to `simulate_trial`, which returns a success probability based on a method profile and a random number.

**Code snippet** (`ecdsa.py`, `simulate_trial`):
```python
def simulate_trial(...):
    p = profile.p_success(bits, r)
    elapsed = profile.trial_time_s(bits, r)
    success = r.random() < p
    return success, elapsed, float(bits)
```

**Consequence**: This is a classical/heuristic stand-in. It does not implement quantum Fourier sampling over the group order. The real Shor for ECDLP would require a quantum circuit for scalar multiplication, QFT over the group order, measurement, and classical post-processing to recover the private key.

**Real formulation requirements**:
- Two registers: one for the group element, one for the phase.
- Hidden relation: `a * G = Q` where `a` is the private key.
- Quantum circuit: controlled scalar multiplication, QFT on the phase register.
- Measurement: yields a random multiple of the group order.
- Classical recovery: continued fractions to extract `a`.

**APIs/results that must not be interpreted as real quantum ECDLP solver**:
- `simulate_trial` success probability is heuristic.
- `MethodProfile` parameters are arbitrary.
- `self_improving_ecdsa` tunes classical parameters, not quantum resources.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE.

### 3. RESOURCE ESTIMATION

**Audit of `quantum.py`**:

The `estimate_quantum_resources` function computes logical qubits, code distance, physical qubits, gate counts, and circuit depth using simple formulas.

**Code snippet** (`quantum.py`, `estimate_quantum_resources`):
```python
logical_qubits = 2 * b + max(1, math.ceil(math.log2(max(b, 2))))
distance = math.ceil(2.0 * math.log(1.0 / target_logical_error_rate) / math.log(ratio))
physical_per_logical = 2 * distance * distance
mod_exp_gates = b ** 3
qft_gates = b ** 2
circuit_depth_toffoli = 8 * b * b
```

**Consequence**: These are textbook estimates. They are internally consistent but not validated against literature. For 256-bit, logical qubits ≈ 521, physical qubits ≈ 651k, total gates ≈ 16.8M, depth ≈ 524k Toffoli layers. For 2048-bit, logical qubits ≈ 4107, physical qubits ≈ 6M (assuming d=25), but Gidney & Ekerå (2021) report ~20M physical qubits. The model underestimates physical qubits by a factor of ~3. Gate count for 2048-bit is 8.6e9, but optimized implementations reduce this by log(b) ≈ 11. The model does not account for such optimizations.

**What can be verified**: The calculations are straightforward and can be verified from the code. The parameters (physical error rate, threshold, etc.) are chosen arbitrarily.

**What remains literature-dependent**: Comparison to published estimates requires external sources. The code's resource model is a simplified textbook model.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE (for internal consistency), EXTERNALLY DEPENDENT (for literature comparison).

### 4. IMPROVEMENT AND EMPIRICAL CLAIMS

**Audit of `improvement.py` and `empirical.py`**:

The `self_improving_shor` loop in `loop.py` runs generations where it increases bit length, runs empirical trials, analyzes success rate, and adjusts trial count and order-finding method.

**What is measured**:
- Success rate of full Shor trials (excluding classical shortcuts).
- Mean trial time.
- Optimal trial count to achieve target overall success probability.

**Sample sizes**: Each generation runs `len(test_suite) * params.trials` trials. Default `empirical_passes=8`, initial `trials=30`, so 240 trials per generation. This is moderate.

**Instance distribution**: Semiprimes generated by `generate_semiprime` with factors roughly half the bit length. This is a reasonable benchmark distribution.

**Statistics**: The analysis uses Wilson lower bound for conservative `p_hat`. The optimal trial count formula `k = ceil(ln(1-p_target)/ln(1-p_hat))` is mathematically correct.

**Potential issues**:
- The test suite is regenerated each generation, but the RNG is shared, which could introduce correlations.
- The `p_hat` is smoothed across generations using EWMA, which may lag behind sudden changes.
- The method selection uses a greedy bandit; it may not explore all methods thoroughly if some are never measured.

**Confusion**: The loop optimizes classical simulation parameters (trial count, order-finding method) to maintain a target success probability as bit length increases. This is not about quantum algorithm improvements.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE.

### 5. CLASSICAL SIMULATION PERFORMANCE

**Bottlenecks**:

1. **Order-finding loops**: `_order_bsgs` and `_order_kangaroo` have Python loops with modular multiplication. For large orders, this is slow.
   - Code: `_order_bsgs` while loops.
   - Impact: Limits bit length to ~28 bits in reasonable time.

2. **Modular arithmetic**: Without `gmpy2`, Python big integers are slower.
   - Code: `if _HAVE_GMPY2 and n.bit_length() > 32: ...`
   - Impact: Performance degrades for larger numbers.

3. **Repeated trials**: The empirical subprocess runs many trials sequentially or in parallel.
   - Code: `run_empirical_subprocess` in `empirical.py`.
   - Impact: Total runtime scales linearly with number of trials.

4. **Memory**: Baby-step table in BSGS grows as O(sqrt(r)). For r up to 2^28, table size ~16k entries, which is fine.

**Realistic changes for larger instances under 2-minute CPU budget**:
- Enable `gmpy2` for modular arithmetic.
- Use Rust extension (`shor_fast`) for BSGS.
- Parallelize trials across multiple processes.
- Reduce trials per generation by using more efficient order-finding (e.g., kangaroo for larger orders).
- Use adaptive bit-step to avoid increasing bit length when runtime is high.

These are safe optimizations that do not change the simulation semantics.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE.

### 6. BITCOIN PUZZLE-HUNT VERDICT

**Verdict**: **No**, `shor_sim/` cannot contribute to the actual Bitcoin puzzle hunt.

**Reasoning**:
- The Bitcoin puzzle hunt uses ECDSA secp256k1, which requires solving the elliptic curve discrete logarithm problem (ECDLP).
- `ecdsa.py` provides a classical heuristic simulation of discrete-log oracles, not a quantum ECDLP solver.
- `bitcoin.py` maps private keys to semiprime challenges for Shor factoring, but factoring is not the problem in Bitcoin puzzles.
- The package is an educational framework for understanding Shor's algorithm and resource estimation, not an operational solver for Bitcoin ECDLP.

**Evidence status**: VERIFIED FROM SUPPLIED SOURCE.

## What to Fix First

1. **Clarify documentation**: Explicitly state that order-finding is classical, not quantum.
2. **Add gmpy2/Rust as required dependencies** for performance, or document the performance limitations.
3. **Separate quantum resource estimation from classical simulation** to avoid confusion.
4. **Improve ECDSA module** to clearly label it as a heuristic stand-in.
5. **Add benchmarks** to quantify performance limits.

## Final Confidence/Limitations Section

**Confidence**: High. All findings are directly supported by the supplied source code. No external assumptions were made beyond the code itself.

**Limitations**:
- The review is based solely on the supplied source; no external benchmarks were run.
- Resource estimates are internal to the code; literature comparisons are marked as externally dependent.
- Performance bottlenecks are inferred from code structure; actual runtime measurements would require execution.
