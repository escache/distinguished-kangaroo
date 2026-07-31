# `cursor/ctheory-puzzle140-math-7f0b` — calibrate C-Theory for puzzle #140

| | |
| --- | --- |
| Pull request | [#77 — Calibrate C-Theory for puzzle #140 using solved k135](https://github.com/escache/distinguished-kangaroo/pull/77) (draft) |
| Commits ahead of merge base | 7 |
| Behind `main` | 3 |
| Files changed | 18 (+4,116 / −9) |
| Last commit | 2026-07-30, Cursor Agent |

Sets out to point C-Theory at the next target and instead produces the most
thorough negative result in the repository.

## The five analyses

**1. `analyze_key_masking_hypothesis.py` — is there a shared unmasked secret?**

Tests whether the puzzle keys are truncations or masks of one value:

* 0 prefix hits and 0 suffix hits at N≥15
* maximum shared leading bits 11, against a random-key control mean of 12.3 —
  the real keys share *less* than random ones
* consecutive-key bit agreement 0.506, indistinguishable from 0.5

Conclusion: each key is an independent full-entropy draw. There is no shared seed
whose entropy could be recovered.

**2. `analyze_deeper_decomposition_limits.py` — does decomposing further help?**

No. The sub-range product equals the original range (entropy is conserved), the
full-tree bit sum matches the key entropy, and the "deep-digit skew" that
motivated deeper levels shows up identically on random integers — it is an
artifact of the map, not a property of the keys.

**3. `backtest_all_keys_slots.py` — a per-key slot backtest over all 83 keys**

Every coordinate is consistent with i.i.d. uniform. Crucially, it identifies the
old pipeline's "100% oracle Δ2" result as **in-sample leakage**, with honest
leave-one-out validation replacing it.

**4. `analyze_puzzle140_breakdown.py` — hierarchical wave tiers and cost**

Produces the #140 search breakdown and fixes a γ3 reporting bug: FUSED
`R2 = 46,771` corresponds to `S3 = 36, γ3 = 0`.

**5. `research/ctheory/predict_puzzle.py` — a reusable predictor**

Reports the decomposed `(S3, γ3, δ3)` with anchor-mismatch warnings instead of the
previous incorrect γ3.

## Bottom line from the PR

> #140 remains a ~2^70 kangaroo problem with no math shortcut. The one avenue not
> ruled out by cross-key analysis is a weak generator (small PRNG seed) — a
> separate test on the generation process, not the key values.

That surviving avenue is exactly what the
[weak-entropy workstream](Weak-Entropy-Research.md) exists to test.

## Files

| Path | Role |
| --- | --- |
| `analyze_key_masking_hypothesis.py` | Masking / shared-seed tests |
| `analyze_deeper_decomposition_limits.py` | Entropy-conservation proof |
| `analyze_puzzle140_breakdown.py` | #140 wave tiers and cost model |
| `backtest_all_keys_slots.py` | 83-key slot backtest with honest leave-one-out |
| `research/ctheory/predict_puzzle.py` | Generic per-puzzle predictor |
| `predict_ctheory_puzzle140.py` | Root launcher |
| `kangaroo_solver/research.py`, `ctheory.py` | Small fixes feeding the above |
| `output/*.json`, `output/*.md` | Six committed result artifacts |

## Running it

```bash
python3 analyze_key_masking_hypothesis.py
python3 analyze_deeper_decomposition_limits.py
python3 backtest_all_keys_slots.py
python3 analyze_puzzle140_breakdown.py
python3 predict_ctheory_puzzle140.py
```

## Landing considerations

* **Depends on [`cursor/puzzle135-solution-c7e2`](Branch-cursor-puzzle135-solution-c7e2.md).**
  The title says "using solved k135" and the backtest covers 83 keys, so it needs
  the #135 key in `data/puzzle_targets.csv` first.
* `tests/test_ctheory_pipeline.py` is edited by one line, presumably for the same
  corpus-count reason.
* The in-sample-leakage finding contradicts claims still present in
  `papers/` on `main`; the manuscript's hypothesis table should be updated as part
  of landing, per `CONTRIBUTING.md`.
* Three commits behind `main` — a trivial rebase.

## Related

* [Evidence and claims](Evidence-and-Claims.md#claim-3--there-is-no-key-generation-shortcut)
* [`cursor/sparse-key-program-test-78d4`](Branch-cursor-sparse-key-program-test-78d4.md) — the same conclusion from a different angle
* [`devin/1785034721-research-console`](Branch-devin-1785034721-research-console.md) — the retraction note
