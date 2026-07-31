# `cursor/sparse-key-program-test-78d4` — sparse key program model sweep

| | |
| --- | --- |
| Pull request | [#61 — Maximal sparse key program model sweep (617 generators)](https://github.com/escache/distinguished-kangaroo/pull/61) (open, not a draft) |
| Commits ahead of merge base | 22 |
| Behind `main` | 66 |
| Files changed | 40 (+147,003 / −0) |
| Last commit | 2026-07-22, Cursor Agent |

Twenty-two commits chasing the idea that consecutive puzzle keys are produced by a
short bit-manipulation program. It ends by disproving itself, which is the useful
part.

## The hypothesis chain

Reading the commit messages in order is a record of a search narrowing and then
collapsing:

1. Sweep 617 candidate generators for a sparse key program.
2. Refine a five-hit combination model — then discover the dial-in was using
   *puzzle addresses* as the oracle rather than the program itself, and fix it.
3. Lock a `co_scale` structured position shift; lock "grow from right" where the
   centre slides left, the tail is reasserted, and one bit is added.
4. Try nested tails: the next key uses the previous key as its tail. Correct the
   grow formula to nest the previous key as low bits rather than a fixed `0x31`.
5. Derive the program backwards: ORIG peels to BTC key #6. Build the full reverse
   chain tip → ORIG → grow(0) → seed #6, which outputs all 82 known keys high to
   low.
6. Model the next key as `frame(t) XOR previous key` with a sliding mid and MSB;
   verify generated candidates against puzzle addresses.
7. Hunt XOR-delta models `key(n) = key(n-1) ^ delta` by backtest; add bit-learn
   predictors and a structured candidate Bloom filter; fix a leave-one-out recall
   bug and refresh the outputs.
8. Finally, distinguish signal from chance.

## The conclusion

From `output/sparse_key_hardthink.md`, as summarised in the PR:

* ORIG is **Rule A** — a fixed-tail `0x31` co-shift — not nested-previous
  (**Rule B**). The two rules coincide only at `frame(0) ⊕ 0x31 = ORIG` and
  diverge immediately afterwards.
* Consecutive BTC puzzle keys behave as ~n-bit random residuals. A sparse MSB and
  mid step cannot generate them.
* The `#70` low-6-bit fingerprint that motivated the whole search is **chance**.
* Dialling in further against puzzle addresses is using the wrong oracle.
* The productive framing is to treat Rules A and B as **program oracles**, not as
  BTC key factories.

## Files

Twelve research scripts under `research/sparse_key_*.py`
(`program_test`, `dial_in`, `coshift`, `grow`, `peel_tree`, `xor_tail`,
`backtest`, `delta_hunt`, `bitlearn`, `bloom`, `investigate`, `hardthink`) plus
their `output/sparse_key_*.{json,txt,md}` artifacts.

## Landing considerations

* **The diff is dominated by one file.** `output/shor_256/all_manifests.json` is
  129,282 lines of the 147,003 added — a `shor_sim manifest --all` dump that has
  nothing to do with sparse keys and was swept in by accident. It should be
  dropped before landing.
* 66 commits behind `main`, and `research/` has been reorganised since.
* The scripts live at `research/sparse_key_*.py` rather than in a topic
  subdirectory, which does not match the current `research/{ctheory,puzzles,…}`
  layout.
* The result is a Tier III falsification and belongs in the manuscript's
  hypothesis table per `CONTRIBUTING.md`, whether or not the code lands.

## Related

* [Evidence and claims](Evidence-and-Claims.md#claim-3--there-is-no-key-generation-shortcut)
* [`cursor/ctheory-puzzle140-math-7f0b`](Branch-cursor-ctheory-puzzle140-math-7f0b.md) — the same conclusion, reached statistically
