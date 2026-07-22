# Leading-zero pubkey research

Eight compressed secp256k1 public keys with ~24 leading zero bits in `x` (kangaroo DP-mask / vanity shape).

## Catalog

| # | Prefix | LZ bits | P2PKH |
|---|--------|---------|-------|
| 0 | `02` | 24 | `1Bx1Q41LEYPbHcbpe1DXgV5Fn7h6cy81aL` |
| 1 | `03` | 24 | `19J5K7ze815NwxcybL7CPtsF5KrWfLs9oJ` |
| 2 | `03` | 25 | `165kteN79eMaXmrzsY2F7ktWNtDJgKdPxq` |
| 3 | `02` | 24 | `1DFQWteBaozRqSKAFqcPRFwRf8dnq7zcsU` |
| 4 | `02` | 24 | `1JSgfDjXFp6UFVgcdCmtf2YAfnYwSkHAdi` |
| 5 | `03` | 24 | `1B3H1BXY1tohgAcRFCELPy1JpPZJPfDEd7` |
| 6 | `02` | 24 | `1FNgggEd6YFxrVrm69q6DZYN8thg68QtuH` |
| 7 | `02` | 24 | `1NAR5JZn1Un44Qq41TMeamXeDoB9r5JHLz` |

## Mask statistics

- Eight independent random pubs all matching a 24-bit x-mask is astronomically unlikely; the set was mask-selected (vanity grind or kangaroo DP export).
- Puzzle pubs with ≥24 LZ bits: **0** / 88
- Repo DP dump (≥24 LZ): **0** / 11

## Corpus membership

- Puzzle hits: `[]`
- DP dump hits: `[]`
- Is Block1 / signer: False / False

## Pairwise structure

- Unique `x`: True
- Hamming(x) mean/min/max: 116.9 / 104 / 129 (random ≈ 128)
- GLV relations: `[]`

## Linear combinations vs research targets

- Hits: `[]`
- Targets: block1, signer, puzzle66, puzzle125, puzzle135, puzzle160

## Generation probes

- Hits: `[]`

## Master-key BSGS

- Bits searched: 28
- `Qi = d·G` hits: `[]`
- `Qi = (k±d)·G` hits: pos `[]` neg `[]`
- Master pub: `022011a9eed57906ae8b9ed0d5890f48194841711dd1d7982cbe52792fb2f8fd2f`
- Master P2PKH: `11NSnFkped1Uev4A9112PstBtdgtaVhqopV`

## Conclusions

- All eight keys are valid compressed secp256k1 pubs with a shared ~24-bit x-mask.
- Mask match rate vs puzzle corpus and the repo DP dump is ~0 — not native targets.
- Pairwise Hamming distances sit near the random 128-bit expectation; no GLV links.
- No pair/triple linear combo equals Block1, signer, or puzzles #66/#125/#135/#160.
- No toy generator hit (x-as-scalar, sha256 counters, master±10k).
- No BSGS hit through 2^28 for Qi=dG or Qi=(k±d)G.
- Best working hypothesis: mask-selected vanity pubs or kangaroo DP exports without distance metadata.
- Recovering d from these alone remains full ECDLP; need privs, distances, or a stated bridge to P/R/w.
