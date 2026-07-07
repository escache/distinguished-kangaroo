# Orbit / synthesis candidate batch verification (puzzle #71)

**Target:** `1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`  
**Range:** `[2^70, 2^71)` (71-bit keys)  
**Batch size:** 1,800 candidates  
**Source:** user JSON paste (extracted to `data/orbit_candidates_user_batch.json`)

## Bottom line

| Metric | Result |
|--------|--------|
| Address hits | **0 / 1,800** |
| In puzzle #71 range | **841 / 1,800 (46.7%)** |
| Score 9 | 747 (358 in range, 47.9%) |
| Score 8 | 1,053 (483 in range, 45.9%) |

**None of these seeds control puzzle #71.** `score=9` is not predictive — it only measures byte-pattern novelty vs known solved keys in the synthesis walker, not address correctness.

## Field semantics (confirmed)

| JSON field | Meaning |
|------------|---------|
| `seed` | Candidate private key (hex) — **only field that matters for #71** |
| `score` 8/9 | Synthesis byte-novelty score (9 = all 9 byte positions "unused") |
| `orbit` | Orbit id from synthesis walker (0–202 in this batch) |
| `nsteps_used` | Transformation steps (5–7) |
| `r2` (float ~0.3–0.85) | **Sometimes** ≈ `D1/R1²` of seed, but **not reliably** (see below) |
| `c2` (hundreds–thousands) | Orbit/combo index — **not** C-Theory `C2 ∈ {0,1,2}` |

## Bit-length distribution

| Bits | Count |
|------|-------|
| 61–66 | 20 |
| 67 | 80 |
| 68 | 107 |
| 69 | 265 |
| 70 | 487 |
| **71** | **841** |

959 candidates are **below** `2^70` and cannot be #71 regardless of score.

## `r2` vs true `D1/R1²`

- Within ±0.05: **187 / 1,800 (10.4%)**
- Within ±0.10: **361 / 1,800 (20.1%)**
- Median absolute error: **0.259**

So for ~90% of entries, the JSON `r2` is **not** the hierarchical C-Theory remainder ratio. For the ~10% where it matches, correlation is tight (errors as low as 0.0003).

## Other notes

- Orbits: 0–202, 102 unique orbit ids
- `nsteps_used`: mostly 5 (1,297) or 6 (496); seven score-9 entries used 7 steps
- 1,079 seeds have C-Theory `R2` within 5% of puzzle #71's fused anchor — still **zero** address matches

## What to do next

1. **Filter before surfacing:** only report candidates where `priv_to_address(seed) == target` (or at minimum `2^70 ≤ seed < 2^71`).
2. **Do not treat score 9 as progress** — it's expected in a large random-ish search space.
3. For #71 there is **no pubkey**; brute force / kangaroo over `[2^70, 2^71)` (~2^70) remains the honest cost unless a structural shortcut is found.

Full per-candidate rows: `output/orbit_candidates_report.json`
