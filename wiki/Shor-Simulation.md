# Shor simulation

`shor_sim/` is a classical simulation of Shor's algorithm that tunes its own
parameters, plus a quantum resource model that estimates what the real thing would
cost. It is the repository's honest counterweight to the "can we shortcut ECDLP"
question: it measures how expensive the quantum route actually is.

## The self-improvement loop

Three subprocesses run every generation, the same measure → analyse → improve
pattern that the [C-Theory self-improvement branch](Branch-cursor-ctheory-self-improve-agents-ac93.md)
later copied:

1. **Empirical** (`empirical.py`) — run `trials` randomised Shor attempts against a
   rolling suite of semiprimes, optionally in a process pool.
2. **Analysis** (`analysis.py`) — Wilson lower bound on the success probability,
   then the optimal trial count `k* = ceil(ln(1-p_target) / ln(1-p_hat))`.
3. **Improvement** (`improvement.py`) — increase trials toward `k*` when the
   aggregate success is below the margin, decrease when the target is met and
   runtime is high, align when below optimum, otherwise hold.

Bit length ramps by one per generation up to `--max-bits`. Everything is
reproducible under `--seed`.

## Modules

| Module | Role |
| --- | --- |
| `core.py` | `factor_with_shor`, `factor_fast`, `multiplicative_order`, semiprime generation, `ORDER_METHODS` |
| `loop.py` | `self_improving_shor()`, `Parameters`, `GenerationRecord` |
| `empirical.py` | Trial batch runner, `success_rate` |
| `analysis.py` | `analyse()`, `optimal_trial_count()` |
| `improvement.py` | `improve_parameters()` |
| `quantum.py` | `estimate_quantum_resources()`, `PLATFORMS`, `QuantumResourceEstimate` |
| `reporting.py` | JSONL logging, trajectory table, three-panel matplotlib plot |
| `circuit.py` | Puzzle → quantum circuit reports (uses `kangaroo_solver.puzzle_db`) |
| `manifest.py` | Deterministic 256-bit Shor factoring manifests per puzzle |
| `primes.py` | `is_prime`, `randprime` — SymPy when available, Miller–Rabin otherwise |
| `cli.py` | The command line |

## Order-finding methods

| Method | Algorithm | Cost for order `r` |
| --- | --- | --- |
| `bsgs` | Iterative-deepening baby-step/giant-step | O(√r) time and memory |
| `brent` | Brent cycle detection on `x → a·x mod N` | Θ(r) time |
| `kangaroo` | Pollard kangaroo over expanding exponent intervals | O(√r) expected per interval |
| `rust` | Native BSGS via the `shor_fast` PyO3 extension | Same as BSGS, lower constant |
| `auto` | Picks per `n`: `gmpy2` + ≥28 bits → `bsgs`; Rust available + ≥40 bits → `rust`; else `bsgs` | — |

Benchmarked speedups quoted in the manuscript: BSGS over Brent is about 28× at 16
bits, 100× at 20 bits, 1300× at 26 bits.

## CLI

```bash
# Self-improving loop with logging and a plot
python3 -m shor_sim.cli run --initial-bits 10 --max-bits 28 --max-gens 20 --seed 0
python3 -m shor_sim.cli run --max-gens 10 --parallel --order-method brent \
    --jsonl output/shor_simulation_log.jsonl \
    --plot output/shor_simulation_trajectories.png

# Quantum resource estimate
python3 -m shor_sim.cli quantum 256

# Compare order-finding methods on one semiprime
python3 -m shor_sim.cli bench --bits 24 --samples 5

# Factor a specific integer
python3 -m shor_sim.cli factor 3233 --method fast

# Bitcoin puzzle circuit reports and 256-bit manifests
python3 -m shor_sim.cli circuit --puzzle 1 --json
python3 -m shor_sim.cli manifest --all --out-dir output/shor_256
```

`run` flags worth knowing: `--p-target` (default 0.92), `--passes`,
`--suite-window`, `--parallel`, `--max-order-steps`, `--order-method`,
`--initial-trials`, `--success-margin`, `--runtime-threshold`, `--relax-factor`,
`--json`, `--jsonl`, `--plot`.

## Quantum resource model

`quantum.py` uses a textbook `b³` Toffoli model:

* Logical qubits `2b + ceil(log2 b)`; surface-code distance `d` from the physical
  error rate; `2d²` physical qubits per logical qubit.
* Modular exponentiation `b³` Toffolis, QFT `b²`, circuit depth `8b²` layers.
* Toffoli time `5.5 · d · cycle_time`, over three platforms: superconducting
  (1 µs), neutral atom (10 µs), trapped ion (1000 µs).
* Reports both a **depth-limited** time (enough parallel T-factories for one
  layer per Toffoli time) and a **sequential** time (a single factory).

For 256 bits:

```
Logical qubits        :          520
Code distance (d)     :           25
Physical qubits       :      650,000
Toffoli gates (mod-exp):   16,777,216
Circuit depth (layers):      524,288

superconducting  1µs      1.2 min depth-limited     38.6 min sequential
neutral_atom    10µs       12 min                    6.43 hr
trapped_ion   1000µs        20 hr                    26.8 day
```

The CLI prints the calibration reference itself: Gidney and Ekerå (2021) estimate
about 8 hours for 2048-bit RSA with 20M qubits at `d=27` and 1 µs cycles, using
windowed arithmetic that needs roughly `log(b)×` fewer gates than this model.

## An important caveat

Shor's algorithm factors integers. Breaking a Bitcoin key is a **discrete log on
secp256k1**, which needs a different quantum algorithm. The `circuit` and
`manifest` commands seed a 256-bit *semiprime* challenge from each known puzzle
key — they are a resource-scale analogy, not an attack. This is stated in
`shor_sim/circuit.py` and in PR
[#60](https://github.com/escache/distinguished-kangaroo/pull/60).

The [shor self-improvement branch](Branch-devin-1785054528-shor-self-improvement.md)
adds `shor_sim/ecdsa.py`, which does model secp256k1 discrete log directly.

## Rust acceleration

```bash
python3 -m pip install maturin
python3 -m maturin develop --release -m rust/shor_fast/Cargo.toml
cd rust && cargo test -p shor_fast --release
```

Exposes `order_bsgs(a, n, max_steps)` and `order_bsgs_big(a, n, max_steps)`.
`rust/README.md` notes that PyO3 call overhead dominates below about 40 bits, so
gmpy2-accelerated Python BSGS usually wins at typical sizes — which is why `auto`
only reaches for Rust at ≥40 bits.

## Benchmarks

```bash
python3 benchmarks/benchmark.py                 # order-finding and loop timing
python3 benchmarks/benchmark.py --which order --markdown
python3 -m shor_sim.cli bench --bits 24
```

## Unmerged work

* [`cursor/bitcoin-shor-circuit-b464`](Branch-cursor-bitcoin-shor-circuit-b464.md)
  (PR #60) — the circuit builder and `shor_sim/bitcoin.py`. Parts of this appear
  to have landed on `main` by another route; the branch still shows a diff.
* [`devin/1785054528-shor-self-improvement`](Branch-devin-1785054528-shor-self-improvement.md)
  (PR #63) — multi-parameter tuning, a UCB method policy, EWMA smoothing, early
  stop, adaptive bit ramp, and the secp256k1 ECDLP mode.
