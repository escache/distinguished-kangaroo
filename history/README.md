# Research history ledger

This directory is the GitHub-visible account of later C-Theory / kangaroo
work that was not on `main` as of 2026-09-05.

Tried / happened / sources are in **commit messages**. GitHub shows those.
Git notes (`refs/notes/research`) are optional local extras and are not
rendered on github.com.

## 2026-12-01

Two methods:

1. **Component / Z3 diagnostics** (Codex `01a230f1`, Grok `01a23134`)
   - Root-domain partition of puzzle intervals does not remove keys.
   - 6,391 forced component transfers: 0 address matches.
   - Nested residual correction worse than a median baseline.
   - ±256 repair: 3,159,349 checks, 0 matches.
   - Z3: curve-only 83/83 SAT; hash/combined SAT only index 1.
2. **Pubkey kangaroo bands** (same Grok session)
   - Puzzle 140 has a public key, so kangaroo is legal.
   - FUSED \(R_2 \pm 0.5\%\) as one merged interval, then complements.
   - Probe is 0.391× a full #140 kangaroo. Exhausting all three jobs is 1.656×.
   - #135 holdout: true \(R_2\) sat in the probe.
   - Do not split into D1 slots: \(\sum\sqrt{w_i}\) exceeds \(\sqrt{W}\).

Artifacts: `history/imported/2026-12-01-component-solver/`,
`output/pubkey_kangaroo_140/`.

## Commands

```bash
python3 solve.py export-kangaroo --puzzle 140 --bands -o output/pubkey_kangaroo_140
PYTHONPATH=. python3 research/ctheory/export_pubkey_kangaroo_bands.py --puzzle 140
PYTHONPATH=. python3 -m pytest tests/test_pubkey_kangaroo_plan.py -q
```
