# distinguished-kangaroo

Reference implementation of the **Unified State-Space Framework for Deterministic
Exploration of Cryptographic Keyspaces**.

The module `unified_keyspace_framework_algorithm.py` provides a complete, modular,
and executable realization of the formal framework, including:

- The global state tuple `S_i = (H_i, B_i, X_i, M_i)` (`CryptoState`)
- A family of deterministic transformation methods (`F_k`) exposed as callables
  and collected in `TRANSFORMATION_REGISTRY`
- Method-selection schedulers `g(i, S_i)` (`RoundRobinScheduler`,
  `EntropyThresholdScheduler`)
- Measurement layers: entropy, Hamming/XOR/integer distance, compressibility,
  invertibility classification, and cycle detection (`MeasurementLayer`)
- Quantum-chaos diagnostics: spectral form factor, nearest-neighbor spacing
  distributions, and pair correlations (`QuantumChaosMetrics`)
- A uniform-random null model with a statistical comparison protocol
- `NumerologyAnalyzer` for empirical Bitcoin puzzle address analysis
- A central `KeyspaceSimulationEngine` that ties everything together

## Requirements

- Python 3.10+
- See [`requirements.txt`](requirements.txt) (`numpy`, `scipy`)

```bash
pip install -r requirements.txt
```

> Note: `numpy` is required for the core framework. `scipy` is only needed for the
> `QuantumChaosMetrics.nnspd_wasserstein_to_gue` Wasserstein-distance metric.

## Usage

Run the built-in end-to-end demonstration:

```bash
python3 unified_keyspace_framework_algorithm.py
```

This runs a deterministic trajectory, compares it against a uniform-random null
model, and demonstrates the numerology analyzer.

### Programmatic example

```python
from unified_keyspace_framework_algorithm import (
    KeyspaceSimulationEngine,
    RoundRobinScheduler,
    TRANSFORMATION_REGISTRY,
    state_from_int,
)

method_ids = [1, 2, 4, 5, 8, 10]
engine = KeyspaceSimulationEngine(TRANSFORMATION_REGISTRY, RoundRobinScheduler(method_ids))

trajectory = engine.run_trajectory(length=256, initial_state=state_from_int(0), method_ids=method_ids)
stats = engine.analyze_trajectory(trajectory)
comparison = engine.run_null_comparison(length=256, n_trials=30)
```
