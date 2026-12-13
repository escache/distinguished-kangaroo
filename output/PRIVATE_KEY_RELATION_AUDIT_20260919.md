# Private-key relationship audit — 2026-09-19

Scope: the C-Theory "private key relationship" work (sequence structure in the
83 solved puzzle keys as the route to #140). All claims below are reproducible
from the repository; commands at the bottom.

## 1. Calibration leak in the Δ2 backtests (Tier I finding)

`strategic_delta2_hints(r2, c2, lo, hi, n)` without `exclude_n` includes the
target key's own Δ2/R2² ratio among its "ratio center" hints. For N≥105 the
true Δ2 then always equals `int(R2² × own ratio)` and sits in the hint list.

Evidence (leave-one-out, 7 keys N=105..135):

| Metric | Leaky harness (historical "100%") | Blind LOO |
|---|---:|---:|
| Δ2 in top-16 strategic hints | 7/7 | **0/7** |
| Δ2 anywhere in hint list | 7/7 | **0/7** |
| R2 in tier jobs (focus) | 7/7 | 7/7 |
| C1 in search order | 7/7 | 7/7 |
| **Full blind slot (R2∧C2∧Δ2∧C1)** | — | **0/7** |

The root `backtest_hunt_pipeline.py` already carried the fix
(`exclude_n` + `simulate_capped_slots`); its capped-128-slot export test reads
**0/7** true slots for N≥105. The two leaking call sites were fixed today:

- `research/ctheory/backtest_hunt_pipeline.py` (`simulate_one`,
  `run_oracle_delta2_test`, `run_backtest` now pass `exclude_n=p.number`)
- `kangaroo_solver/joc_methods.py::backtest_hunt_pipeline`
  (now passes `exclude_n=n`; the JOC corpus backtest's "100% hunt_pipeline"
  for N≥105 was the same artifact)

Production exports for unknown #140 are unaffected (all 7 high-N ratios are
legitimate calibration there).

## 2. What the plan actually requires (Tier I math)

`k = R1³ + C1·R1² + D1`, `R1 = R2³ + C2·R2² + Δ2`, with `D1 ∈ [0, R1²)`,
`Δ2 ∈ [0, R2²)`. For fixed (R2, C2, C1) the k-windows over adjacent Δ2 are
disjoint: `g(Δ2+1) − g(Δ2) ≈ 3·R1² > R1²`. So a D1 kangaroo slot at the wrong
Δ2 can never contain `k` — **the plan requires the exact quadruple
(R2, C2, Δ2, C1)**; only D1 is searched continuously.

Per-tier blind probabilities for #140:

| Tier | P (blind) | Evidence |
|---|---|---|
| R2 exact, in FUSED top-96 | ~0.4–0.57 | LOO fused ranks 15/158/34/279/458/40/258 |
| R2 in focus-tier jobs (±3%) | 7/7 LOO | `build_research_jobs` |
| C2 ∈ {0,1,2} | 1 (all covered) | high-N C2 = 0,0,0 for N≥125 |
| **Δ2 exact, in 16 hints** | **~16/R2² ≈ 7×10⁻⁹** | 0/7 LOO; ratios look uniform |
| C1 ∈ {0,1,2} | ~1 (c1=3 needs a sliver of width 3·R1+1) | cubic-split bound |

The planned 96–128-slot GPU D1 export therefore has expected success
≈ P(R2)·P(C2)·P(Δ2)·P(C1) ≈ 10⁻⁹–10⁻⁸ per batch, **not** the 100% the
leaky backtest suggested. Expected-value note: a batch is EV-favorable vs
classical kangaroo (2^70.6 ops) only if P(Δ2-in-hints) ≳ 4×10⁻⁶, i.e. ~4× the
current hint count, or if Δ2 structure is found.

## 3. Sequence structure search (83-key corpus)

Ran on all solved keys (N=1..135), C-Theory identities exact on 83/83:

- **R2 tier is real**: `R2/2^(N/9)` has σ ≈ 0.018 (N≥67) vs ≈ 0.095 for a
  uniform key; linear fit predicts 0.9777 for N=140 → R2(140) ≈ 47,065,
  consistent with FUSED 47,274 / gap5 47,621 / linreg 47,085.
- **Δ2 tier is uniform (no exploitable structure found)**:
  Δ2/R2²: mean 0.398, σ 0.335 vs uniform 0.289; no linear/N-mod-k/R2-mod-k/
  k-mod-p/c1/c2 recurrence signal (gap5 ratio recurrence: 0/6 LOO close).
  Weak N%10 log-residual sign pattern (4/7 negative for N≡0, 5/7 positive for
  N≡5) is contradicted by the two newest points (N=115, N=135).
- **D1 tier, weak signals only**:
  - `d1r(N)` linear fit: σ_resid 0.194 vs 0.289 uniform; `d1_linreg(140)=0.957`.
  - N=125/130/135 d1r = 0.774/0.696/0.982 and within-range position u ≥ 105
    has mean 0.588 (top half) → band center c = 0.97 used for the CPU hunt.
  - 5-step ratio preservation: |d1r(N)−d1r(N+5)| < 0.003 only for pairs
    (13,18), (48,53), (105,110), (115,120) of 78; high-N pairs ≥120 are loose.
## 4. CPU banded-BSGS D1 hunt for #140 (continue-trying)

`research/ctheory/cpu_band_d1_hunt.py` (new): BSGS over a D1 band of
width w = 2^40 centered at c·R1² (c = 0.97); shared 2^20 baby-step table.
Blind slot list: FUSED top-32 R2 × C2=0 × {Δ2=gap5-pred, Δ2=range-est} ×
C1∈{0,1,2}, plus top-8 R2 × C2∈{1,2} — 288 slots. Protocol self-tested on
the known #135 key (recovers true D1, verifies k135·G = P135).

Honest P (quadruple-aware — the batch only hits if the exact
(R2, C2, Δ2, C1) quadruple is in the list AND D1 lands in the band):

    P_quad  = P(R2∈top-32) · P(C2=0) · (2 Δ2 candidates / R2²) · P(C1 full)
            = (1/7 LOO) · (4/7) · (2/2.24e9) · 1  ≈ 7.3e-11
    P_total = P_quad · w/R1² = 7.3e-11 · 2^40/2^93.05 ≈ 7.2e-27

(An earlier draft quoted 288·w/R1² ≈ 3e-14; that was double-counting —
it treated the 288 slots as independent D1 chances instead of
P(quadruple)·w/R1². The slot list tests 288·2^40 ≈ 2^48.9 distinct k
values of the 2^139 range — the Δ2 exact-value requirement is the
dominant 1/R2² factor either way.)

This is a cheap, batchable complement to the GPU farm, not a substitute;
if it misses, the next batch widens R2 coverage or the band.

Batch 2 (launched in parallel, `--top-r2 96 --d2 gap5est+ratios`): top-96
R2 × C2=0 × 8 Δ2 candidates (gap5-pred, range-est, 7 high-N ratio
centers) × C1∈{0,1,2} = 2688 slots; P_quad ≈ 8.7e-10, P_total ≈ 9e-26.

## 5. Recommendation

1. Treat Δ2 as the bottleneck. The next research priority is Δ2 structure
   (or an algorithm that does not require the exact Δ2 — e.g. the joint
   (Δ2,D1) 2-D kangaroo at ~2^63 ops per (R2,C2,C1), which for top-32 R2
   costs ≈ classical kangaroo and is therefore only worthwhile if the R2
   list shrinks or GPU multi-target DP sharing is used).
2. Re-run the JOC/backtest corpus numbers with the fixed harnesses before
   quoting them again (this audit supersedes `output/joc_methods_backtest.md`
   and the "100%" rows of `output/ctheory_hunt_backtest.md`).
3. GPU plan (unchanged, now honestly priced): anchor tier 3 slots →
   narrow 96 → lattice top-200, with ~10⁻⁹ EV per 96-slot batch unless
   Δ2 structure lands.

## Reproduce

```bash
cd distinguished-kangaroo-main
PYTHONPATH=. python3 backtest_hunt_pipeline.py            # fixed root backtest
PYTHONPATH=. python3 research/ctheory/backtest_hunt_pipeline.py
PYTHONPATH=. python3 research/ctheory/blind_loo_backtest.py   # + output/ JSON/MD
PYTHONPATH=. python3 research/ctheory/backtest_joc_methods.py --min-n 105
PYTHONPATH=. python3 research/ctheory/cpu_band_d1_hunt.py --selftest
PYTHONPATH=. python3 research/ctheory/cpu_band_d1_hunt.py --run
python3 -m pytest tests/test_joc_methods.py -q
```
