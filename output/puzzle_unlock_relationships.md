# Puzzle unlocking relationships

## TRAILING decomposition (confirmed)

```
TRAILING_138 = (DP11_distance << 106) | rest106
  dist32   = 0x19df1071  → puzzle #29 tier (DP11)
  rest106  = 0x19a37363851bba21a2db1a8eb95  → in puzzle #105 range
  full     = 0x677c41c59a37363851bba21a2db1a8eb95  → in puzzle #135 range
```

## Distance → tier ladder (binary)

| DP | Distance bits | Puzzle tier | In range | Is key |
|----|---------------|-------------|----------|--------|
| 06 | 31 | #31 | True | False |
| 08 | 31 | #31 | True | False |
| 10 | 30 | #30 | True | False |
| 11 | 29 | #29 | True | False |

Distance bit-lengths sum to **121**; XOR = `0x55536fb`

## Metadata gaps (2^n tier encoding)

| DP | Gap bits | 2^n tier |
|----|----------|----------|
| 06 | 512 | #9 |
| 08 | 1024 | #10 |
| 10 | 256 | #8 |
| 11 | 138 | — |

## Range overlap map

- **#29** (solved): DP11_distance_32b
- **#71** (unsolved): low71_of_TRAILING
- **#105** (solved): rest106_suffix
- **#135** (unsolved): TRAILING_138

## Numeric tier links

- #29 → #30: consecutive tier (+1)
- #30 → #31: consecutive tier (+1)
- #29 → #31: DP11→DP06/08 distance bit-width ladder
- #31 → #135: gap 104 tiers to TRAILING target
- #71 → #64: 71 − 7 = 64 (weak)
- #71 → #135: 71 + 64 = 135
- #110 → #135: 110 + 25 = 135 (on-chain relay → target)
- #121 → #135: sum(distance bit-lengths) + 14 = 135
- #138 → #135: trailing width − 3 = 135
- #105 → #135: rest106 suffix sits in #105 range; #105 solved

## Unlock chain (what each tier unlocks)

- **#29** (solved): DP11 walk distance bit-length → tier label, not key
- **#30** (solved): DP10 walk distance bit-length → tier label, not key
- **#31** (solved): DP06/08 walk distance bit-length → tier label, not key
- **#8** (solved): DP10 metadata gap 256=2^8 → structural (gap encodes 2^n tier)
- **#9** (solved): DP06 metadata gap 512=2^9 → structural
- **#10** (solved): DP08 metadata gap 1024=2^10 → structural
- **#105** (solved): 106-bit suffix of TRAILING (rest106) → numeric range hint only
- **#71** (OPEN): low 71 bits of TRAILING → unsolved target overlap
- **#110** (solved): #110 relay OP_RETURN bookend → trace [X] narrative only
- **#135** (OPEN): TRAILING_138 center / GPU target → Block1 w / signer d / #135 key (ECDLP)

## Dead ends

- DP distances are not puzzle private keys (verified for #29–#31)
- rest106 is in #105 range but is not k105
- TRAILING_138 is in #135 range but is not k135
- low71 is in #71 range but is not k71
- XOR/sum of solved keys #29–#31, #105, #110 does not yield w or d
- No puzzle private key equals Block1 w or signer d (all 160 tested)
- DP distances do not combine to w/d via xor/sum

## Interpretation

Puzzle 'unlocking' is tier-labeling, not key reuse. Binary walk distances label #29–#31; TRAILING = (DP11 distance << 106) | rest106 where rest106 ∈ #105 range and full value ∈ #135 range. On-chain #110 relay points at [X]=r with tier 110; 110+25=135. Solving #135 or finding w in trailing-66 window is the practical unlock — lower tiers do not algebraically reveal w/d.
