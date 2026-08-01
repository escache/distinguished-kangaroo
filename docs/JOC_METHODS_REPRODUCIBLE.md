# JoC Methods — Reproducible Research Steps

This document describes how to run the **Journal of Cryptology–derived method layer**
on solved Bitcoin puzzle keys and integrate results with the C-Theory hunt pipeline.

## What was implemented

| Component | Path | Role |
|-----------|------|------|
| Method registry | `kangaroo_solver/joc_methods.py` | Tier I/II/III classification, applicability, backtests |
| Corpus backtest CLI | `research/ctheory/backtest_joc_methods.py` | Batch validation on known keys |
| Root launcher | `backtest_joc_methods.py` | Same CLI from repo root |
| Tests | `tests/test_joc_methods.py` | 12 unit/integration tests |
| Pipeline hook | `evaluate_hunt_slot()` | Per-slot ops estimate before GPU dispatch |

Methods mapped from JoC literature:

| ID | Tier | Pubkey-only? | Backtest on known keys |
|----|------|--------------|------------------------|
| `interval_dlog` | I | yes | D₁ leaf kangaroo ops vs full puzzle |
| `csp_slot` | I | yes | CSP admits true (R₂,C₂,Δ₂,C₁) slot |
| `hunt_pipeline` | II | yes | Blind planner hit rate |
| `reencoding_audit` | I | yes | Corpus: re-encoding never shrinks range |
| `ddl_bounds` | III | no | DDL error model O(M/T²) — not applicable blind |
| `ec_hnp_synthetic` | III | no | MSB bits needed if oracle existed |
| `cover_attack` | II | n/a | Falsified for secp256k1 |
| `extension_field_ic` | II | n/a | Falsified for prime field |
| `genus_isogeny` | II | n/a | Falsified for genus-1 curve |

## Prerequisites

```bash
# Environment (Cursor Cloud: already installed)
pip install -e ".[dev]"
```

Use `python3`, not `python`.

## Step 1 — Run JoC corpus backtest

```bash
# Full 83-key corpus (default)
python3 research/ctheory/backtest_joc_methods.py

# High-N calibration band only
python3 research/ctheory/backtest_joc_methods.py --min-n 105
```

Outputs:

- `output/joc_methods_backtest.json` — full per-key metrics
- `output/joc_methods_backtest.md` — summary table

List registered methods:

```bash
python3 research/ctheory/backtest_joc_methods.py --list-methods
```

## Step 2 — CSP ordering backtest (complementary)

```bash
python3 research/ctheory/backtest_csp_orderings.py --min-n 105
python3 research/ctheory/backtest_csp_orderings.py --graph 135 --reencoding
```

Outputs: `output/csp_ordering_backtest.json`, `output/ctheory_constraint_graph.json`

## Step 3 — Blind hunt pipeline simulation

```bash
python3 backtest_hunt_pipeline.py
```

Outputs: `output/hunt_pipeline_backtest.json`

## Step 4 — Structural cubic identity backtest

```bash
python3 backtest_ctheory.py
```

Outputs: `output/ctheory_backtest.json`

## Step 5 — Unit tests (gate)

```bash
python3 -m pytest tests/test_joc_methods.py tests/test_ctheory_csp.py -q
```

## Step 6 — Pipeline slot evaluation (before GPU)

After `wrapped_export` or CSP search yields a candidate slot:

```bash
python3 research/ctheory/backtest_joc_methods.py --evaluate-slot 130 \
  --r2 21782 --c2 0 --delta2 <DELTA2> --c1 2 \
  --d1-lo <LO> --d1-hi <HI>
```

Or from Python:

```python
from kangaroo_solver.joc_methods import evaluate_hunt_slot

ev = evaluate_hunt_slot(
    130,
    r2=21782, c2=0, delta2=..., c1=2,
    d1_lo=..., d1_hi=...,
    r2_pct=0.05,
)
print(ev.d1_ops_estimate, ev.csp_reachable)
```

## Step 7 — Full improve cycle (agentflow)

```bash
python3 -m agentflow runbook examples/ctheory_improve_runbook.json --goal "JoC methods gate"
```

The improve runbook now includes `joc_methods_backtest` after hunt simulation.

## Interpreting results

### Tier I (always run)

- **`interval_dlog`**: `success=true` means true D₁ lies in narrowed interval.
  `ops_speedup_vs_full_puzzle` shows decomposition benefit per key.
- **`csp_slot`**: `success=true` means Tier I propagators admit the true coordinate tuple.
- **`reencoding_audit`**: Expect 100% `entropy_grows` — do **not** use re-encoding to narrow GPU slots.

### Tier II (heuristic)

- **`hunt_pipeline`**: `success=false` on a key means current FUSED R₂ / Δ₂ hints would miss it blind.
  Use to tune `research.py` before changing export tier.

### Tier III (oracle-only — not blind hunt)

- **`ec_hnp_synthetic`**: Reports how many MSB bits would be needed **if** a side-channel oracle existed.
  Puzzle addresses are pubkey-only → not applicable in production.
- **`ddl_bounds`**: Theoretical DDL error; needs paired group-element oracles.

### Structural falsifications (secp256k1)

- `cover_attack`, `extension_field_ic`, `genus_isogeny` → `applicable=false`.
  Documented so literature survey does not get misapplied to #135.

## Known caveats

1. **Puzzle #135 draft key** in `data/puzzle_targets.csv` may fail `high_n_minmax` D₁ interval
   and default `r2_pct=0.01` R₂ window — use `r2_pct=0.05` for CSP reachability tests.
2. JoC methods layer does **not** replace `wrapped_export.py` or GPU kangaroo.
3. EC-HNP and DDL are included for **research completeness**, not blind pubkey recovery.

## References (JoC volumes surveyed)

- Pollard kangaroo: J. Cryptol. 13(4), 2000
- Dinur–Keller–Klein DDL: J. Cryptol. 33(3), 2020
- Wesolowski VDF: J. Cryptol. 33(4), 2020
- Song Tian genus-3 isogenies: J. Cryptol. 34(3), 2021
- Cover attacks: J. Cryptol. 36(4), 2023
- EC-HNP: J. Cryptol. 39(2), 2026

See conversation / wiki for full volume 33–39 tables.
