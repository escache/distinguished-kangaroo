# `cursor/puzzle135-solution-c7e2` — record a verified puzzle #135 key

| | |
| --- | --- |
| Pull request | [#76 — Record verified puzzle #135 private key](https://github.com/escache/distinguished-kangaroo/pull/76) (draft) |
| Commits ahead of merge base | 1 |
| Behind `main` | 0 |
| Files changed | 7 (+53 / −12) |
| Last commit | 2026-07-30, Cursor Agent |

The highest-stakes unmerged branch in the repository: it marks puzzle #135 as
solved.

## What it does

* Writes the private key to `output/solution_puzzle135.txt` and a decomposition
  breakdown to `output/puzzle135_solution_analysis.json`.
* Sets the key and a `2026-07-30` solve date in `data/puzzle_targets.csv`.
* Updates the `README.md` status line to say #135 is solved and the corpus is now
  83 keys.
* Adjusts the corpus counts in `tests/test_cli_clustering.py`,
  `tests/test_set_bits_analysis.py`, and asserts #135 is solved in
  `tests/test_ctheory_phase_solver.py`.

## The key verifies

Running the repository's own secp256k1 code on the key from the PR reproduces the
on-chain public key:

```
in range [2^134, 2^135): True
derived pub: 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
target  pub: 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
match: True
```

Address `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`. The arithmetic is not in question.

## Where it came from matters

The PR describes the key as *"provided in this session"* — supplied to the agent,
not produced by this repository's pipeline. No hunt log, GPU manifest or
collision record accompanies it. Whatever solved #135, it was not C-Theory.

## It falsifies the pipeline's own predictions

The recorded C-Theory decomposition of the real key:

| Field | Value |
| --- | --- |
| R1 | 33,408,134,995,656 |
| C1 | 0 |
| R2 | **32,207** |
| C2 | 0 |
| Δ2 | 108,621,913 |
| D1 | 1,095,669,992,983,440,262,514,076,850 |
| Position in range | 71.2% |

Against the two live hypotheses:

* **FUSED R2 predicted 31,341.5** — off by 865.5, about 2.7%, outside the ±1%
  window that the `minimal` tier stakes one slot on and outside ±3%.
* **TRAILING implied R2 = 32,003** — also wrong, and the branch confirms
  `TRAILING_138` is not `k135`.

So the branch simultaneously delivers the answer and demonstrates that the
narrowing machinery would not have found it.

## Landing considerations

* **Downstream dependency.** [`cursor/ctheory-puzzle140-math-7f0b`](https://github.com/escache/distinguished-kangaroo/pull/77)
  calibrates against "solved k135" and runs an 83-key backtest. It only makes
  sense once this lands.
* **Corpus counts ripple.** Every test and report that hardcodes 82 needs review,
  not just the three test files touched here.
* **`data/` is gitignored** with two force-added exceptions, so the CSV change
  needs `git add -f` to stick.
* **Provenance should be documented.** `CONTRIBUTING.md` asks for the
  decomposition path "for reproducibility"; a key with no derivation trail does
  not meet that bar, even though it verifies.
* **The manuscript is not updated.** `papers/bitcoin_research_manuscript.md` and
  the `output/ctheory_*` reports still treat #135 as the open target.

## Related

* [Evidence and claims](Evidence-and-Claims.md#claim-2--puzzle-135-has-a-verified-private-key-on-an-unmerged-branch)
* [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md)
* [`cursor/ctheory-puzzle140-math-7f0b`](https://github.com/escache/distinguished-kangaroo/pull/77)
