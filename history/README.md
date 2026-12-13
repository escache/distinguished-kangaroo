# Research history ledger

This directory is the GitHub-visible account of C-Theory / kangaroo methods:
what was tried, when, and what happened.

GitHub `main` is never rewritten. See `LINEAGES.md`.

Tried / happened / sources are in **commit messages** and in
`archive-commits.md`. Git notes (`refs/notes/research`) are local extras;
the same text is copied here under `notes/` because github.com does not
render git notes.

## 2026-12-01 on `main`

1. **Component / Z3 diagnostics** (PR #137, `6e8bdf2`)
   - Root-domain partition of puzzle intervals does not remove keys.
   - 6,391 forced component transfers: 0 address matches.
   - Nested residual correction worse than a median baseline.
   - ±256 repair: 3,159,349 checks, 0 matches.
   - Z3: curve-only 83/83 SAT; hash/combined SAT only index 1.
2. **Pubkey kangaroo bands** (PR #137, `7e4d0fd`)
   - Puzzle 140 has a public key, so kangaroo is legal.
   - FUSED \(R_2 \pm 0.5\%\) as one merged interval, then complements.
   - Probe is 0.391× a full #140 kangaroo. Exhausting all three jobs is 1.656×.
   - #135 holdout: true \(R_2\) sat in the probe.
   - Do not split into D1 slots: \(\sum\sqrt{w_i}\) exceeds \(\sqrt{W}\).
3. **Full ledger overlay** (this recording)
   - 36 local reconstructed commits written to `archive-commits.md` / `.jsonl`.
   - Conversation catalog (4217 atlas rows).
   - Remaining methodology scripts, checks, and audit reports that were only
     in the local working tree, excluding WIF dumps and `research-archive/`.

Artifacts: `history/imported/2026-12-01-component-solver/`,
`output/pubkey_kangaroo_140/`.

## Commands

```bash
python3 solve.py export-kangaroo --puzzle 140 --bands -o output/pubkey_kangaroo_140
PYTHONPATH=. python3 research/ctheory/export_pubkey_kangaroo_bands.py --puzzle 140
PYTHONPATH=. python3 -m pytest tests/test_pubkey_kangaroo_plan.py -q
```
