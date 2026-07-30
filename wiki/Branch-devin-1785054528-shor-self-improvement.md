# `devin/1785054528-shor-self-improvement` — make the shor_sim loop genuinely adaptive

| | |
| --- | --- |
| Pull request | [#63 — Make shor_sim self-improvement loop genuinely adaptive](https://github.com/escache/distinguished-kangaroo/pull/63) (open, not a draft) |
| Commits ahead of merge base | 4 |
| Behind `main` | 35 |
| Files changed | 12 (+1,751 / −38) |
| Last commit | 2026-07-26, arialmohan |

On `main`, [`shor_sim`](Shor-Simulation.md) tunes exactly one parameter: the trial
count. This branch turns it into a real meta-optimiser and adds a secp256k1
discrete-log mode.

## Multi-parameter tuning

`Parameters` gains `order_method`, `max_order_steps` and chunking knobs, and
`improve_parameters` searches candidate `ORDER_METHODS` each generation instead of
holding the method fixed.

| Flag | Effect |
| --- | --- |
| `--method-policy ucb --ucb-c` | Cost-minimising UCB1 over candidate order-finding methods; default stays `greedy` |
| `--tune-order-steps` | Self-tunes the period-finding step cap from success and runtime |
| `--p-hat-alpha`, `--no-smoothing` | EWMA smoothing of the success estimate |
| `--early-stop --patience --stability-tol` | Convergence detection and early stop |
| `--max-bit-step --ramp-time-threshold` | Adaptive bit ramp; `--fixed-ramp` restores the legacy +1 per generation |
| `--tsv` | Machine-parseable output, plus richer verbose timing columns |

Everything stays reproducible under `--seed`.

## The secp256k1 ECDLP mode

The more consequential addition. `shor_sim/ecdsa.py` (436 lines) implements
pure-Python secp256k1 point arithmetic and per-method discrete-log oracle
profiles, then reuses the same adaptive loop to find the cheapest
method-and-trial configuration that reaches `--p-target`:

```bash
shor-sim ecdsa --initial-bits 20 --max-bits 90 --max-gens 16 \
    --tune-methods --method-policy ucb \
    --candidate-methods bsgs kangaroo hybrid shor --seed 29
```

This closes the gap noted on the [Shor simulation](Shor-Simulation.md) page: the
`circuit` and `manifest` commands on `main` model *factoring* a semiprime seeded
from a puzzle key, which is a resource analogy rather than the real problem.
`ecdsa` models the discrete log that actually protects a Bitcoin key.

## Tests

New: `tests/test_ecdsa.py` (65 lines). Updated: `test_loop.py` (+239),
`test_improvement.py` (+175), `test_shor_analysis.py` (+34).

The PR notes a pre-existing, unrelated failure in `test_reduction_export.py`
caused by glob ordering — since fixed on `main` by
`devin/1785143895-fix-reduction-manifest` (PR #68).

## Landing considerations

* 35 commits behind `main`, and `shor_sim/cli.py` (+403 lines here) has changed
  since — expect a substantial rebase in the CLI.
* Overlaps with [`cursor/bitcoin-shor-circuit-b464`](Branch-cursor-bitcoin-shor-circuit-b464.md),
  which also modifies `shor_sim/cli.py` and `__init__.py`. Land one, then rebase
  the other.
* The default behaviour is preserved throughout (`greedy` policy, `--fixed-ramp`
  available), so landing it should not change existing results.

## Related

* [Shor simulation](Shor-Simulation.md)
* [`cursor/bitcoin-shor-circuit-b464`](Branch-cursor-bitcoin-shor-circuit-b464.md)
