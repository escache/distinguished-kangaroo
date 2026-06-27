# shor-sim

**Autonomous self-improving classical simulation of Shor's algorithm**, with
bit-length scaling, mathematical–empirical optimisation, and quantum
resource/speedup analysis.

This is a Python implementation of the framework described in the accompanying
technical report. It couples three subprocesses in a closed loop and scales the
target integer's bit length by exactly one bit per generation, providing a
concrete testbed for studying the classical-versus-quantum scaling gap of integer
factorisation.

## Overview

For each *generation* the autonomous loop:

1. **Ramps** the target bit length up by one (capped at `max_bit`) and refreshes
   a small rolling test suite of freshly generated semiprimes.
2. **Empirical subprocess** — runs the core classical Shor procedure
   (period finding + classical post-processing) as a Monte-Carlo batch across
   the suite, optionally in parallel via `ProcessPoolExecutor`. Order finding
   defaults to an `O(sqrt(r))` baby-step/giant-step (BSGS) algorithm (see
   [Period finding](#period-finding-bsgs-vs-brent)).
3. **Mathematical analysis subprocess** — aggregates statistics (NumPy mean/std
   of runtime, average observed order) and derives, in closed form, the minimal
   number of trials `k` needed to reach a target success probability:

   ```
   k = ceil( ln(1 - p_target) / ln(1 - p_hat) )
   ```

   where `p_hat` is a *conservative* (Wilson lower-bound) estimate of the
   per-trial success probability computed from the genuine order-finding runs.
4. **Improvement subprocess** — rule-based hill-climbing on the trial count:
   increase trials toward the optimum when success is below target, relax them
   when the target is comfortably met and runtime is high.

Each generation also produces a **quantum resource estimate** (logical/physical
qubit counts via the surface code, and `O(b^3)` / `O(b^2)` gate complexity for
modular exponentiation / QFT) so the polynomial quantum scaling can be contrasted
with the exponential classical cost.

## Installation

```bash
pip install -r requirements.txt
# or install the package (provides the `shor-sim` console script):
pip install -e .
```

Python 3.10+ is required. `numpy` and `sympy` are used as in the report, but the
code degrades gracefully (a pure-Python Miller–Rabin prime generator and a
NumPy-free aggregation fallback) if they are unavailable.

## Usage

### Command line

Run the self-improving loop:

```bash
shor-sim run --initial-bits 10 --max-bits 28 --max-gens 20 --p-target 0.92 --seed 0
# equivalently, without installing:
python -m shor_sim.cli run --seed 0
```

Emit machine-readable JSON instead of the human summary:

```bash
shor-sim run --max-gens 12 --json --seed 0
```

Choose the order-finding algorithm (BSGS is the default):

```bash
shor-sim run --order-method bsgs   # O(sqrt(r)) baby-step/giant-step (default)
shor-sim run --order-method brent  # Theta(r) cycle detection (slower)
```

Print quantum resource estimates for a given bit length:

```bash
shor-sim quantum 28
shor-sim quantum 2048
```

Benchmark the two order-finding methods on a random semiprime:

```bash
shor-sim bench --bits 24 --samples 6
```

## Period finding: BSGS vs Brent

Period finding (computing the multiplicative order `r = ord_N(a)`) is the
classical bottleneck. Two interchangeable algorithms are provided:

- **`bsgs`** (default) — baby-step/giant-step with *iterative deepening*. We seek
  the least `r > 0` with `a^r ≡ 1 (mod N)`; writing `r = i·m + j` gives
  `a^j = (a^{-m})^i`, so we tabulate baby steps `a^0..a^{m-1}` and walk giant
  steps `(a^{-m})^i` until they collide, doubling `m` until a solution is found.
  This runs in **`O(sqrt(r))`** time and memory.
- **`brent`** — Brent cycle detection on `x -> a·x mod N`, whose cycle length is
  exactly `ord_N(a)`. Simple, `O(1)` memory, but **`Theta(r)`** time.

Because the worst-case order is `r = Theta(N)`, BSGS gives an `O(2^{b/2})` worst
case versus Brent's `O(2^b)` — a quadratic speedup that matches the `Theta(sqrt(r))`
complexity claimed in the report. Representative `bench` numbers on a 24-bit
semiprime (orders ~5×10^6):

| method | total time (6 bases) |
| --- | --- |
| `bsgs` | ~0.006 s |
| `brent` | ~3.7 s |

This lets the self-improving loop scale comfortably past the previous ~28-bit
wall (e.g. to 36+ bits) on a single node.

The BSGS finder also applies two constant-factor optimisations: the baby-step
table is **extended incrementally** across deepening passes (rather than rebuilt
each time), and the giant scan **returns on the first collision** (provably the
exact order). Together these are ~1.5–1.7× faster than the naive form. The
parallel empirical subprocess additionally **chunks trials per worker** to amortise
`ProcessPoolExecutor` IPC overhead (~2.4× wall-clock speedup with `--parallel`).

### Library

```python
from shor_sim import self_improving_shor, factor_with_shor, estimate_quantum_resources

history, params = self_improving_shor(initial_bit_length=10, max_gens=20, seed=0)
print("converged trial count:", params.trials)

# A single classical Shor attempt:
result = factor_with_shor(15)
print(result.success, result.factor)   # e.g. True 3

# Quantum resource model:
est = estimate_quantum_resources(2048)
print(est.logical_qubits, est.physical_qubits)
```

## Package layout

| Module | Responsibility |
| --- | --- |
| `shor_sim/core.py` | Order finding (BSGS / Brent), single Shor trial, semiprime generation |
| `shor_sim/empirical.py` | Monte-Carlo empirical subprocess (serial / parallel) |
| `shor_sim/analysis.py` | Statistical aggregation + closed-form optimal trial count |
| `shor_sim/improvement.py` | Rule-based hill-climbing on the trial count |
| `shor_sim/quantum.py` | Quantum resource-estimation model |
| `shor_sim/loop.py` | The autonomous self-improving loop with +1-bit scaling |
| `shor_sim/cli.py` | Command-line interface |
| `shor_sim/primes.py` | Prime utilities (SymPy with pure-Python fallback) |

## Testing

```bash
pip install pytest
pytest
```

## Notes & limitations

The classical period-finding oracle remains the fundamental bottleneck. The
default BSGS finder runs in `O(sqrt(r))` time/memory, so its worst case is
`O(2^{b/2})` — a quadratic improvement over the `Theta(r)` Brent walk, but still
*exponential in `b/2`*. This is precisely the point the report makes: classical
algorithmic and statistical efficiency gains lower the constants and the
exponent base, yet only a true quantum algorithm removes the exponential barrier
entirely. The default `max_bit` cap of 28 keeps execution and memory practical
out of the box (BSGS memory grows as `O(sqrt(N))`); use `--max-bits` to push
further and `--max-order-steps` to bound runaway period finding on hard
instances.

## License

MIT
