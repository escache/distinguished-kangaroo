# `devin/1785034721-research-console` — Research Console and the honest status note

| | |
| --- | --- |
| Pull request | [#62 — Add visual Research Console + honest puzzle-status note](https://github.com/escache/distinguished-kangaroo/pull/62) (open, not a draft) |
| Commits ahead of merge base | 2 |
| Behind `main` | 35 |
| Files changed | 12 (+704 / −0) |
| Last commit | 2026-07-26, arialmohan |

Two unrelated things in one branch: a browser UI for the research CLIs, and the
document that retracts the repository's headline claim. The second is why this
branch matters most.

## 1. `output/PUZZLE_STATUS_NOTE.md` — the retraction

A per-target "what is actually missing" table, and an explicit correction of the
C-Theory advantage claim. Its own framing:

> Where it conflicts with older cost claims in
> `papers/bitcoin_research_manuscript.md` §4.16 or `output/ctheory_puzzle135.md`,
> **this note supersedes them.**

The correction, in four steps:

1. `k = R1³ + C1·R1² + D1` is a **tautology** — a greedy mixed-radix rewrite that
   holds for essentially any integer, verified on 1000/1000 random 134-bit values.
   "Exact on 82/82 keys" therefore carries no predictive information.
2. The `S3…S8` anchors are functions of the bit length alone and collapse to 1 at
   `N = 135`.
3. A bijective decomposition cannot reduce search entropy; splitting into `m`
   slots costs `√m ×` the single-interval kangaroo unless a predictor discards
   slots.
4. FUSED R2 is a weak predictor (53.5% within ±1%). With ≈2^29.9 Δ2 candidates per
   `(R2, C2)`, a ±3% window spans ≈2^43.9 slots, so honest expected work is
   ≈**2^91** — worse than plain kangaroo at ≈2^68.

The per-target table is the clearest statement of the repository's real position:

| Target | Missing |
| --- | --- |
| #135 | GPU compute only, ≈2^67–68 kangaroo operations. No verified shortcut. |
| #71 | The **public key**. Blind search is ≈2^70 address derivations. |
| Block 1 `w` | A second independent equation. `w ≡ A + B·d (mod n)` is one equation in two unknowns. |
| #160 / `solve_user_signature` | The signature's nonce scalar *is* #160's key, so recovering it is the same ECDLP over a ≈2^159 interval. |
| Milk Sad / weak entropy | Nothing algorithmic — it works, but the vulnerable wallets are already drained. |

It also lists the generator hypotheses that failed held-out validation (XOR
transitions, LFSR with Berlekamp–Massey, 2-adic recurrences, BIP32 leveled
derivation, iterated hashing, arithmetic progressions) and explains why the
creator's documented method — a deterministic wallet child key plus a bit mask —
is provably closed to seed recovery.

And it names what to keep: PWSK, the weak-entropy scanners, the BEC audit
envelope, and the reproducibility discipline.

The branch adds "Superseded" pointers to `papers/bitcoin_research_manuscript.md`
and `output/ctheory_puzzle135.md`. Because it never merged, **`main` still carries
the superseded text without the pointer**.

## 2. `console/` — the Research Console

A stdlib-only local web UI for running the repository's CLIs.

```bash
python3 console/server.py --port 8100
```

| File | Role |
| --- | --- |
| `console/tools.py` | Catalog of 26 whitelisted tools in 6 groups (kangaroo pipeline, C-Theory, decompose, weak entropy, PWSK, Shor sim). Each stores its command as an `argv` list plus typed parameters with choices, defaults and required flags. |
| `console/server.py` | `ThreadingHTTPServer` with `GET /api/tools`, `POST /api/run`, `GET /api/artifacts`, `GET /api/artifact?path=` |
| `console/{index.html,app.js,style.css}` | Grouped tool sidebar, auto-generated form per tool, live stdout and stderr with the exact argv, and an artifacts tab rendering `output/` |

The security model is the interesting part: commands are only ever vetted catalog
entries executed as argv lists, never shell strings; unknown tool ids, wrong
parameter types and out-of-choice values are rejected; artifact reads are confined
to `output/` via `resolve_artifact()` with path-traversal guards; and expensive
operations default to safe modes (the C-Theory run defaults to `--export-only`,
and Milk Sad `--full-space` is simply not exposed). `subprocess.run` gets a
900-second timeout.

`tests/test_console.py` covers argv construction, every rejection path, and the
traversal guard.

## Landing considerations

* 35 commits behind `main`.
* Landing the status note means reconciling it with the manuscript and with
  [`cursor/puzzle135-solution-c7e2`](Branch-cursor-puzzle135-solution-c7e2.md),
  which asserts #135 is solved — the note's "#135 needs GPU compute only" line
  would need revisiting.
* The console duplicates part of the [AgentFlow](AgentFlow.md) dashboard's role
  but is much simpler and points at research CLIs rather than runbooks. Worth
  deciding which one is the front door before landing both.
* The two halves are independent and could be split into separate PRs; the status
  note is the one that should not wait.

## Related

* [Evidence and claims](Evidence-and-Claims.md#claim-1--the-c-theory-speedup-was-retracted)
* [Kangaroo and C-Theory](Kangaroo-and-C-Theory.md)
