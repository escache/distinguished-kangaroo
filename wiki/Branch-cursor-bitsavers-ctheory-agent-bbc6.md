# `cursor/bitsavers-ctheory-agent-bbc6` — literature hunt for C-Theory analogues

| | |
| --- | --- |
| Pull request | [#78 — Add bitsavers.org C-Theory research agent](https://github.com/escache/distinguished-kangaroo/pull/78) (draft) |
| Commits ahead of merge base | 4 |
| Behind `main` | 0 |
| Files changed | 10 (+1,313 / −0) |
| Last commit | 2026-07-30, Cursor Agent |

Asks a question nobody else in the repository asked: has anyone published this
decomposition before?

```
k  = R1³ + C1·R1² + D1
R1 = R2³ + C2·R2² + Δ2
S_L = ⌊2^((N−1)/3^L)⌋
```

Two agents search for it — one over the [bitsavers.org](http://bitsavers.org)
historical computing archive, one over current internet literature.

## Verdict: no identical published structure

| Rank | Analogue | Score | Same structure? |
| ---: | --- | ---: | --- |
| 1 | Horner nested polynomial form | 55 | partial — syntax only |
| 2 | Balanced ternary (powers of 3) | 50 | partial — anchors only |
| 3 | Hybrid binary-ternary number systems | 48 | partial — mixed radix |
| 4 | Decomposable polynomials `f = g ∘ h` | 45 | partial |
| 5 | OEIS A002813 cubic recurrence | 42 | partial |
| 6 | Depressed cubic / Cardano | 40 | partial |
| — | GLV scalar split | 35 | **no** — different mathematics, already falsified in-repo |
| — | Kangaroo solvers, forum formulas, twists | ≤15 | no |

The bitsavers side found that "cubic" in TX-0 and PDP-8 material refers to the
**Qubic** game — a naming collision. The genuine weak analogues there are
Whirlwind ternary memos and polynomial-factorisation notes.

Read together with the
[#140 analysis](https://github.com/escache/distinguished-kangaroo/pull/77), the result is
consistent: the structure is novel because it is a tautological rewrite, not
because it is a discovery nobody made.

## Files

| Path | Role |
| --- | --- |
| `research/scans/search_bitsavers_ctheory.py` | Bitsavers IndexByDate agent (585 lines, no recursive crawl) |
| `research/scans/search_ctheory_structure_web.py` | Internet literature catalogue and classifier |
| `examples/bitsavers_ctheory_runbook.json` | AgentFlow runbook driving the bitsavers agent |
| `examples/bitsavers_ctheory_offline_runbook.json` | Offline variant using the committed fixture |
| `examples/ctheory_structure_web_runbook.json` | Runbook for the literature catalogue |
| `tests/fixtures/bitsavers/pdf_IndexByDate_sample.txt` | Fixture so the tests run without network |
| `tests/test_bitsavers_ctheory_search.py`, `tests/test_ctheory_structure_web_search.py` | 12 tests |

## Running it

```bash
python3 -m agentflow runbook examples/ctheory_structure_web_runbook.json
python3 -m agentflow runbook examples/bitsavers_ctheory_runbook.json \
    --goal "C-Theory structure hunt"
```

Reports land in `output/ctheory_structure_web_hits.md` and
`output/bitsavers_ctheory_hits.md`.

```bash
python3 -m pytest -q tests/test_ctheory_structure_web_search.py \
    tests/test_bitsavers_ctheory_search.py     # 12 passed
```

## Landing considerations

* Adds three runbooks to `agentflow.toml` and seven `.gitignore` entries.
* The agents hit the public internet, so the offline runbook and the committed
  fixture are what keep the tests deterministic — keep both.
* Deliberately does not recursively crawl bitsavers; it reads the IndexByDate
  listing only.
* No conflicts: zero commits behind `main`.

## Related

* [Evidence and claims](Evidence-and-Claims.md#claim-3--there-is-no-key-generation-shortcut)
* [AgentFlow](AgentFlow.md) — the runbook driver
* [Glossary](Glossary.md#c-theory)
