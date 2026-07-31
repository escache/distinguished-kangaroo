# `cursor/bitcoin-shor-circuit-b464` — 256-bit Shor circuit builder

| | |
| --- | --- |
| Pull request | [#60 — Add 256-bit Shor quantum circuit builder for known Bitcoin puzzle keys](https://github.com/escache/distinguished-kangaroo/pull/60) (open, not a draft) |
| Commits ahead of merge base | 1 |
| Behind `main` | 66 |
| Files changed | 5 (+656 / −0) |
| Last commit | 2026-07-22, Cursor Agent |

Adds a quantum circuit specification layer that maps each known puzzle private key
to a deterministic 256-bit Shor factoring circuit.

## What it adds

| Path | Role |
| --- | --- |
| `shor_sim/bitcoin.py` | Loads known puzzle keys from `data/puzzle_targets.csv` and derives `(N, p, q, base)` semiprime challenges by SHA-256 seeding |
| `shor_sim/circuit.py` | Builds the textbook Shor circuit structure and exports OpenQASM 2.0 for small demos |
| `shor_sim/cli.py` | The `circuit` subcommand |
| `tests/test_circuit.py` | 8 tests |

Circuit shape per puzzle: a 512-qubit counting register for phase estimation, a
256-qubit work register for modular arithmetic, 768 qubits total. Resource
estimates come from the existing `quantum.py` model. Full 256-bit gate expansion is
structural only (~16.8M Toffoli gates estimated); explicit gates are emitted only
for `--bits <= 12`.

```bash
python3 -m shor_sim.cli circuit --puzzle 1 --json
python3 -m shor_sim.cli circuit --list-known
python3 -m shor_sim.cli circuit --puzzle 1 --bits 8 --expand --openqasm puzzle1.qasm
```

## The caveat the PR states itself

> Shor's algorithm factors integers; Bitcoin ECDLP on secp256k1 requires a
> separate quantum discrete-log approach.

The circuit seeds a 256-bit *semiprime* challenge from each key. It is a
resource-scale analogy consistent with
`papers/series/paper21_quantum_resources.tex`, not an attack on secp256k1. The
discrete-log side is what
[`devin/1785054528-shor-self-improvement`](Branch-devin-1785054528-shor-self-improvement.md)
adds with `shor_sim/ecdsa.py`.

## Overlap with `main`

A different `shor_sim/circuit.py` reached `main` while this PR stayed open, so the
two are not identical and the branch is not simply superseded:

| | `main` | This branch |
| --- | --- | --- |
| `shor_sim/circuit.py` | present | different implementation |
| `shor_sim/bitcoin.py` | **absent** | adds it |
| `circuit` flags | `--puzzle`, `--all`, `--json` | plus `--key`, `--list-known`, `--bits`, `--expand`, `--openqasm` |

So the OpenQASM export, the explicit `(N, p, q, base)` derivation in `bitcoin.py`,
and key-based invocation are still unique to the branch. Landing it means
reconciling two versions of `circuit.py`, not applying a clean patch — diff
against current `main`, not against the merge base.

## Related

* [Shor simulation](Shor-Simulation.md)
* [`devin/1785054528-shor-self-improvement`](Branch-devin-1785054528-shor-self-improvement.md)
