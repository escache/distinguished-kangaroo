# ECDLP reduction research — speed & space

## Complexity estimates (Pollard kangaroo group ops ≈ 2.08·√W)

| Range | Bits | Est. ops | vs full 2^256 |
|-------|------|----------|---------------|
| Full secp256k1 | 256 | 7.08e+38 | 1× |
| Trailing-66 window | 66 | 1.79e+10 | 3.96e+28× |
| Puzzle #135 full | 134 | 3.07e+20 | 2.31e+18× |

## Implemented techniques

| Technique | Space | Speed | Status |
|-----------|-------|-------|--------|
| Linear w↔d binding (Aranyn) | 2 unknowns → 1 ECDLP | 1× | implemented |
| Trailing metadata window | 2^256 → 2^66 (heuristic) | 2^95 fewer ops vs full | implemented; CPU miss |
| Cached jump table (precomputed j·G) | 1× | ~2–4× CPU | implemented |
| Scaled tame herd (∝ W^¼) | more memory | ~1.5–2× collision rate | implemented |
| Adaptive DP bit mask | tunable memory | optimal √W collision | implemented |
| BSGS for ≤40-bit sub-windows | √W memory | O(√W) deterministic | implemented |
| GLV endomorphism (half-scalar mul) | 128+128 bit decomposition | ~2× scalar mul | implemented (analysis) |
| GLV 2D kangaroo (full 256-bit) | 2^128 → 2^64 per dim | ~2^32 vs naive | not_implemented |
| GPU RCKangaroo / JeanLucPons | 1× | 100–1000× vs CPU | export only |
| DP workfile merge (11 binary DPs) | instant if collision exists | skip search | partial (no GPU merge) |
| Puzzle-tier range overlap (#135) | 2^256 → 2^134 | 2^61 vs full | documented |

## GLV decomposition (TRAILING center)

- k1 bits: 256
- k2 bits: 256
- GLV splits any scalar into ~128+128; does not alone narrow interval

## Top search windows (lowest estimated cost first)

| Rank | Label | Bits | Est.ops | DP bits | #135 overlap |
|------|-------|------|---------|---------|--------------|
| 1 | XOR_distances±40b | 39.0 | 1.54e+06 | 16 | — |
| 2 | TRAILING_138±40b | 40.0 | 2.18e+06 | 17 | 40.0b |
| 3 | rest106±40b | 40.0 | 2.18e+06 | 17 | — |
| 4 | dist32<<106±40b | 40.0 | 2.18e+06 | 17 | 40.0b |
| 5 | LOW71±40b | 40.0 | 2.18e+06 | 17 | — |
| 6 | A_z/s±40b | 40.0 | 2.18e+06 | 17 | — |
| 7 | B_r/s±40b | 40.0 | 2.18e+06 | 17 | — |
| 8 | XOR_distances±48b | 47.0 | 2.47e+07 | 20 | — |
| 9 | TRAILING_138±48b | 48.0 | 3.49e+07 | 21 | 48.0b |
| 10 | rest106±48b | 48.0 | 3.49e+07 | 21 | — |
| 11 | dist32<<106±48b | 48.0 | 3.49e+07 | 21 | 48.0b |
| 12 | LOW71±48b | 48.0 | 3.49e+07 | 21 | — |
| 13 | A_z/s±48b | 48.0 | 3.49e+07 | 21 | — |
| 14 | B_r/s±48b | 48.0 | 3.49e+07 | 21 | — |
| 15 | XOR_distances±52b | 51.0 | 9.87e+07 | 22 | — |
| 16 | TRAILING_138±52b | 52.0 | 1.40e+08 | 22 | 52.0b |
| 17 | rest106±52b | 52.0 | 1.40e+08 | 22 | — |
| 18 | dist32<<106±52b | 52.0 | 1.40e+08 | 22 | 52.0b |
| 19 | LOW71±52b | 52.0 | 1.40e+08 | 22 | — |
| 20 | A_z/s±52b | 52.0 | 1.40e+08 | 22 | — |

## Recommended next actions

1. **GPU RCKangaroo** on top-ranked windows — export via `ecdlp_reduction_research.py export`
2. **Merge** `output/dp_set_for_merge.txt` with GPU workfiles (11 binary DPs)
3. **Sweep** untried centers: `rest106`, `dist32<<106`, `LOW71`, `XOR_distances` at 58–74 bits
4. **BSGS** any ≤40-bit sub-window inside trailing metadata
5. **GLV 2D kangaroo** (not yet coded) if trailing hypothesis fails — splits 256→128+128

Machine-readable: `ecdlp_reduction_research.json`
