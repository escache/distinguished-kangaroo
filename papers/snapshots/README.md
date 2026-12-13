# Committed backtest snapshots

Pinned outputs from `python3 backtest_ctheory.py` for reproducibility without regenerating.

| File | Description |
|------|-------------|
| `ctheory_backtest.md` | Human-readable 82-key report |
| `ctheory_backtest.json` | Machine-readable metrics for figures |
| `ctheory_arithmetic.md` | Machine-checked theorems behind `ctheory_arithmetic.tex` |
| `ctheory_arithmetic.json` | Same results, machine-readable |

Regenerate: `python3 backtest_ctheory.py && cp output/ctheory_backtest.* papers/snapshots/`

Regenerate the arithmetic snapshot (writes both files in place, non-zero exit on
any failed check): `python3 scripts/verify_ctheory_theorems.py`
