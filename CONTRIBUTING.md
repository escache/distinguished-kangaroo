# Contributing to distinguished-kangaroo

Thank you for helping advance systematic Bitcoin puzzle / ECDLP research. This repo prioritizes **reproducible scripts**, **logged negative results**, and **honest complexity accounting**.

## What to contribute

| Area | How |
|------|-----|
| **C-Theory validation** | Run `python3 backtest_ctheory.py`; add solved keys to `VERIFIED` in `kangaroo_solver/ctheory.py` when new puzzles are cracked |
| **Falsification** | Implement hypothesis → script → `output/` log → Tier I/II/III label in `papers/bitcoin_research_manuscript.md` Appendix D |
| **GPU hunts** | Export via `export_ctheory_gpu_d1.py`; run on Vultr per `vultr/GPU_PLAYBOOK.md`; post manifest + miss/hit to `output/` |
| **On-chain OSINT** | Extend scanners in repo root; document in `output/*.md` |
| **Figures** | `python3 scripts/plot_ctheory_figures.py` → `papers/figures/` |
| **Tests** | `python3 -m pytest -q` — add tests for any new `kangaroo_solver/` logic |

## Development setup

```bash
pip install -e ".[dev]"
pip install matplotlib   # optional, for figures
python3 -m pytest -q
python3 backtest_ctheory.py
python3 analyze_ctheory_puzzle135.py --self-test
```

## Evidence tiers (required for claims)

1. **Tier I** — Reproducible structural identity (e.g. cubic 82/82)
2. **Tier II** — Heuristic / metadata-guided search (e.g. TRAILING R₂)
3. **Tier III** — Falsified with logged zero-hit scan

Do not promote Tier II hypotheses to Tier I without verification on the unsolved target.

## Pull request checklist

- [ ] `python3 -m pytest -q` passes
- [ ] New empirical claims have `output/` artifact or stdout in PR description
- [ ] GPU cost uses `kangaroo_solver/gpu_cost.py` assumptions or documents deviation
- [ ] Manuscript appendix updated if hypothesis table changes
- [ ] No credentials, API keys, or `.env` files committed

## Responsible disclosure

Puzzle and Block 1 targets are public challenges. If you recover a key:

1. Verify via pubkey/address derivation
2. Claim on-chain if you choose to exercise ownership
3. Document the decomposition path for reproducibility

## Manuscript

Full technical report: `papers/bitcoin_research_manuscript.md`  
LaTeX (Shor sim): `papers/main.tex`

Questions: open a GitHub issue with the hypothesis, command run, and observed stdout.
