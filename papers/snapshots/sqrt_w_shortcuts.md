# √W shortcuts — research note

Pollard kangaroo on an interval of width \(W\) costs ~\(2.08\sqrt{W}\) group ops
in this repo (`kangaroo_solver/kangaroo.py`, `reduction.kangaroo_ops_estimate`).
There is **no known asymptotic shortcut** that beats \(O(\sqrt{W})\) for generic
ECDLP on secp256k1. Real gains here come from shrinking \(W\), allocating budget
better, or speeding the group op — not from breaking \(\sqrt{\,\cdot\,}\).

## Classical law

| Target | Width \(W\) | Est. ops \(2.08\sqrt{W}\) |
|--------|-------------|---------------------------|
| Full secp256k1 | \(2^{256}\) | ~\(2^{128.06}\) |
| Puzzle #135 full range | \(2^{134}\) | ~\(2^{68.06}\) |
| One C-Theory D₁ slot | ~\(2^{92}\) | ~\(2^{47}\) |
| Same slot + `high_n_minmax` (~54% width cut) | ~\(2^{88.5}\) | ~\(2^{45.3}\) |

Theorem (informal, manuscript §2): expected hops scale as \(O(\sqrt{W})\) with
empirical constant ≈ 2.08. BSGS is the same order with \(\Theta(\sqrt{W})\) memory.
Generic-group lower bounds (Shoup-style) say you cannot do asymptotically better
with a black-box group algorithm.

## What counts as a “shortcut” here

### 1. Shrink \(W\) (only structural lever)

Ops scale as \(\sqrt{W}\), so cutting width by factor \(\alpha\) cuts ops by \(\sqrt{\alpha}\).

| Lever | Effect on #135 | Status |
|-------|----------------|--------|
| C-Theory identity → D₁ kangaroo per \((R_2,C_1)\) | full \(2^{68}\) → ~\(2^{47}\)/slot | Tier I identity + Tier II slots |
| `two_phase` R₂ filter | 2,429 → 1,195 R₂ (51%); fewer slots | LOO 6/12 at \(N\geq 75\) |
| `high_n_minmax` / `two_phase_high_n` D₁ band | ~54% width → ops ×\(\sqrt{0.46}\approx 0.68\) | LOO 4/6 (#105–130); union 6/6 |
| Miss ladder widen | restore width only after miss | never invent new asymptotics |

**Not a break:** if the prior/band misses the true key, you paid less on the wrong
interval and must widen (ladder). Coverage risk ≠ crypto break.

### 2. Prior-weighted budget (constant-factor, same \(\sqrt{W}\))

PWSK allocates \(b_i \propto \pi_i\cdot\sqrt{w_i}\) (`kangaroo_solver/pwsk.py`,
`pwsk_budget.py`). Explicitly: *not a sub-√W break*. Against the matching prior it
reduces expected hops by a constant; against a flat prior it collapses to classical.

### 3. Faster group ops (wall-clock only)

| Engine | Typical gain | Asymptotics |
|--------|--------------|-------------|
| `rust/kangaroo_fast` | ~40–50× vs Python herd | still \(2.08\sqrt{W}\) ops |
| CUDA `herd_step` / `d1_search` | TBD (stubs → kernels) | same |
| External PSC/RC bridge | GPU DP kangaroo | same |

Throughput multiplies wall time; it does not change ops-bit estimates.

### 4. Pipeline shortcuts (orchestration, not math)

`kangaroo_solver/ctheory_stack/shortcuts.py`:

- skip if `SOLVED.txt` already has the key
- drop zero-width slots
- order minimal R₂ first
- prefer Rust/CUDA executor
- **block Tier III** methods on the hot path

These save wasted runs; they do not reduce \(\sqrt{W}\).

## False shortcuts (Tier III — do not retry)

Documented in `papers/CTHEORY_CHEATSHEET.md` and `tier_discipline.py`:

- Blind universal D₁/R₁² or Δ₂/R₂² ratio heuristics
- Wrapped CT at \(N\geq 105\), \(W=7\)
- `puzzle_bounded_d1` as a free narrow at high \(N\)
- Remainder R₀/ε sub-kangaroo instead of full D₁
- TRAILING / DP distances / LOW71 as private keys
- GLV-as-#135-solver without a true interval shrink
- Popcount bands as search narrowing

These look like shortcuts past \(\sqrt{W}\) but failed logged scans.

## Stacked effect (honest accounting)

For one #135 narrow slot with D₁ band hit:

\[
\frac{2.08\sqrt{W_{\mathrm{narrow}}}}{2.08\sqrt{W_{\mathrm{full}}}}
\approx \frac{2^{45.3}}{2^{68}} \approx 2^{-22.7}
\]

plus fewer slots from R₂ filter, plus ~50× Rust wall-clock, plus PWSK constant.
**All of that is still \(O(\sqrt{W_{\mathrm{eff}}})\)** for whatever effective interval
you actually search. Miss → widen along the ladder; never invent a sub-√ algorithm.

## Literature: constant-factor √W shortcuts (arxiv / ePrint)

None of these beat \(O(\sqrt{W})\). They shrink the **leading constant**.
Floor heuristic for generic groups: ~\(\sqrt{\pi W/2}\approx 1.25\sqrt{W}\)
(rho birthday; interval DLP cannot be asymptotically easier than full-group DLP
when \(W=|G|\)).

### Kangaroo / Gaudry–Schost family (low memory)

| Method | Heuristic avg ops | Source |
|--------|-------------------|--------|
| Classical Pollard kangaroo | ~\(3.3\sqrt{W}\) (early) | Pollard 1978 |
| van Oorschot–Wiener (DP) | \((2+o(1))\sqrt{W}\) | parallel kangaroo |
| Serial Gaudry–Harley / this repo | ~\(2.08\sqrt{W}\) | used in `kangaroo_ops_estimate` |
| Sharp analysis (avg \(x\) uniform) | \((2+o(1))\sqrt{b-a}\) | [arxiv:0812.0789](https://arxiv.org/abs/0812.0789) |
| 3-kangaroo | ~\(1.818\sqrt{W}\) | [ePrint 2010/617](https://eprint.iacr.org/2010/617) Galbraith–Pollard–Ruprai |
| 4-kangaroo | ~\(1.715\sqrt{W}\) | same |
| Gaudry–Schost (4-style) | ~\(1.661\sqrt{W}\) | same paper |
| 5-kangaroo | ~\(1.737\sqrt{W}\) | [arxiv:1501.07019](https://arxiv.org/abs/1501.07019) |
| 7-kangaroo | ~\(1.719\sqrt{W}\) | same thesis |
| Negation / equiv. classes (EC) | ~\(1.36\sqrt{W}\) theory; ~\(1.46\)–\(1.49\) practice | [ePrint 2010/615](https://eprint.iacr.org/2010/615) Galbraith–Ruprai (Gaudry–Schost + \(\{P,-P\}\)) |

**Implication for this repo:** moving from `2.08` → `~1.71` (4-kangaroo) is
~\(1.21\times\) fewer group ops; → `~1.36` (negation GS) is ~\(1.53\times\).
That is **<1 bit** of security — useful engineering, not a hunt strategy change.
Standard kangaroo **cannot** natively use equivalence classes; need Gaudry–Schost
style walks (2010/615).

### Memory-heavy interval methods

| Method | Notes | Source |
|--------|-------|--------|
| BSGS (Pollard average) | ~\(\frac{4}{3}\sqrt{W}\) ops, \(\Theta(\sqrt{W})\) RAM | classical |
| Interleaved BSGS | beats kangaroo/GS on interval when RAM fits | improved ECDLP BSGS (Galbraith et al.) |
| Two grumpy giants + baby | better average-case than naive rho/BSGS for **full group**; not the right tool for large interval DLP | [ePrint 2012/294](https://eprint.iacr.org/2012/294) Bernstein–Lange; [arxiv-adjacent PDF](https://cr.yp.to/elliptic/grumpy-20120709.pdf) |

For #135 D₁ slots (\(W\sim 2^{92}\)), \(\sqrt{W}\) table size is infeasible → stay
in the kangaroo / DP family.

### secp256k1 automorphisms (full-group rho; partial for interval)

| Lever | Effect | Caveat |
|-------|--------|--------|
| Negation map \(\{P,-P\}\) | ~\(\sqrt{2}\) fewer rho ops | interval: use 2010/615, not naive kangaroo |
| GLV endomorphism (secp256k1) | another ~\(\sqrt{2}\) on 2D walks | speeds **ops**, does not shrink puzzle \(W\); Tier III if treated as #135 key oracle |
| Negation + GLV stacked | up to ~\(2\times\)–\(4\times\) vs naive rho | still \(\Theta(\sqrt{n})\) for full curve |

This repo already stores DPs by \(x\)-coordinate (`use_negation=True`) — a
**partial** negation optimization for collisions, not a full equivalence-class walk.

### Quantum / weak-key side notes (off hot path)

- Shor / quantum ECDLP challenges: classical plateau ~114-bit interval on secp256k1 cited in [arxiv:2508.14011](https://arxiv.org/abs/2508.14011) — engineering progress, not asymptotic.
- Removable weak keys / Cheon-style auxiliary input: [arxiv:2011.07483](https://arxiv.org/abs/2011.07483) — irrelevant unless auxiliary structure exists (puzzle keys are not that).

### Not found in literature

No peer-reviewed classical algorithm claims \(o(\sqrt{W})\) for generic elliptic-curve
interval DLP. Open questions are about the **optimal constant** among multi-kangaroo
variants (is 4-kangaroo best?), not whether \(\sqrt{\,\cdot\,}\) can be removed.

## Gap vs this codebase

| Literature shortcut | In repo? |
|---------------------|----------|
| `2.08√W` estimate + DP kangaroo | yes |
| DP \(x\)-key negation | yes (partial) |
| 3/4-kangaroo / Gaudry–Schost | **no** |
| Full \(\{P,-P\}\) equivalence walks (~1.36) | **no** |
| GLV 2D interval walks | **no** (and not a Tier-I #135 plan) |
| Interleaved BSGS for tiny windows | maybe for \(W\lesssim 2^{40}\) only |
| C-Theory / PWSK / Rust–CUDA | yes (repo-specific; shrink \(W\) or wall time) |

Highest-value **algorithmic** follow-ups (still \(O(\sqrt{W})\)): implement 4-kangaroo
or Gaudry–Schost+negation on the Rust herd; keep C-Theory narrowing as the
dominant \(W\) lever.

## Practical doctrine

1. Plan with C-Theory / Σ (shrink candidate \(W\)).
2. Allocate with PWSK (\(\pi\cdot\sqrt{w}\)).
3. Execute with Rust base → CUDA modules when ready.
4. Optionally cut the leading constant (4-kangaroo / negation GS) — <1 bit.
5. Enforce with agentflow gates; block Tier III.
6. On miss: widen (ladder), do not “try a cleverer √W break.”

## Key code

- `kangaroo_solver/kangaroo.py` — `2.08 * sqrt(width)`
- `kangaroo_solver/pwsk.py` — prior stratification disclaimer
- `kangaroo_solver/pwsk_budget.py` — slot budgets \(\propto \pi\sqrt{w}\)
- `kangaroo_solver/ctheory_stack/shortcuts.py` — orchestration shortcuts
- `kangaroo_solver/tier_discipline.py` — false-shortcut deny list
- `research/analysis/ecdlp_reduction_research.py` — comparative ops table
- `papers/snapshots/sqrt_w_shortcuts.md` — this note
