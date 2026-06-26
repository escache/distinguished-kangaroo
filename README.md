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
   (Brent-based period finding + classical post-processing) as a Monte-Carlo
   batch across the suite, optionally in parallel via `ProcessPoolExecutor`.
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

Print quantum resource estimates for a given bit length:

```bash
shor-sim quantum 28
shor-sim quantum 2048
```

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
| `shor_sim/core.py` | Brent period finding, single Shor trial, semiprime generation |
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

The classical period-finding oracle (Brent's cycle detection) remains the
fundamental bottleneck: its expected cost is `Theta(sqrt(r))` and worst-case
exponential in `b/2`. All improvements here are statistical-efficiency gains, not
asymptotic ones — which is precisely the point the report makes about why only a
true quantum algorithm removes the exponential barrier. The default `max_bit`
cap of 28 keeps execution practical on a single node; use `--max-order-steps` to
bound runaway period-finding on large instances.

## License

MIT
