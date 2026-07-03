# Range data applicability scan

Tests whether **TRAILING_138**, **LOW71**, **rest106**, and reduction windows apply to
early 50 BTC coinbase addresses / active signers — **not** Aranyn-only.

## Summary

| Check | Result |
|-------|--------:|
| Targets (pubkeys/addresses) | 35 |
| Direct hit: range center scalar × G = target pubkey | **0** |
| Early coinbase pubkey = puzzle challenge pubkey | **0** |
| TRAILING/LOW71 falls in puzzle #71/#135 key range | 3 tier hits |
| Unproven kangaroo pairings (early addr × our window) | 754 |

## Direct scalar hits

**None.** No early coinbase pubkey equals `TRAILING×G`, `LOW71×G`, or other range centers.

## Early coinbase = puzzle pubkey

**None.**

## Puzzle targets where our windows overlap

- **#71** `(puzzle #71 range)` (None BTC) — ✅ applicable
  - Windows: LOW71±40b, LOW71±48b, LOW71±52b
- **#105** `(puzzle #105 range)` (None BTC) — ✅ applicable
  - Windows: rest106±40b, rest106±48b, rest106±52b, rest106±58b
- **#135** `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` (13.5 BTC) — ✅ applicable
  - Windows: TRAILING_138±40b, dist32<<106±40b, TRAILING_138±48b, dist32<<106±48b, TRAILING_138±52b

## Early coinbase addresses + our range data

**Not applicable without extra binding.**

Our range metadata (TRAILING_138 ± N bits, LOW71, rest106) was derived from the
Aranyn DP binary / Block 1 puzzle — not from these miner pubkeys.

- **471 unspent** early 50 BTC coinbases: full ~2^128 ECDLP each
- **29 spent** coinbase keys: no ECDSA weakness; range centers don't map to their pubkeys
- Running TRAILING-centered kangaroo on e.g. block 9 `0311db93…` would be **unfounded**

## What *is* applicable

1. **Puzzle #135** (`16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`) — TRAILING_138 ∈ #135 range; GPU kangaroo ~2^67
2. **Puzzle #71** (`1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`) — LOW71 window overlaps #71 key range (~2^35 kangaroo if center holds)
3. **Puzzle #105** — rest106 ∈ #105 range (already solved)
4. **Reduction windows** in `output/ecdlp_reduction_research.json` — use on puzzle pubkeys, not random coinbases
