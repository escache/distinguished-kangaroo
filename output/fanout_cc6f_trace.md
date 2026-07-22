# Fan-out cluster trace — `cc6fd48a…c6ada4`

Seed: [cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4](https://mempool.space/tx/cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4)

## Cluster snapshot

| Tx | Block | In→Out | Exact 0.99 | Hits |
|----|-------|--------|------------|------|
| `cc6fd48acc8a8ad0…` | 425817 | 2→192 | 88 | none |
| `e9417675fdfa7bd7…` | 426592 | 3→89 | 47 | none |
| `4edbc5cb55b8ae62…` | 425817 | 1→2 | 1 | none |
| `71d5a8d5752a12d7…` | 425269 | 2→46 | 16 | none |

- Unique output addresses across cluster txs scanned: **247**
- Shared outs between 0.99 fan-outs: **52**
- Direct puzzle/vanity/watch outs: **0**

## Source

- Apex P2SH: `34SkbknSLtsScbkGxkHcxqA3JqAt1s1161`
- Lifetime: **430367.2197922 BTC** across 126 txs
- Role: High-volume P2SH consolidation wallet feeding a tree of n*0.99 BTC withdrawal fan-outs (2016). Unlabeled in public explorers checked; behavior is custodial/exchange-pipeline.
- Upstream fan-out-like txs on backtrace: 9

## Backward trace (largest-input BFS)

- Visited txs: 20
- Needle hits on path: **0**

### Path (depth-ordered)

- d0 `cc6fd48acc8a8ad04a…` blk 425817 2→192 exact0.99=88 ← 1wHjZV2DHrGS1NGfZX15uANB1WMBePKYz (0.0265), 1QC6eW3vCWi2AxfckfKnkV6BLDk7JRNLAj (231.2997)
- d1 `4edbc5cb55b8ae6242…` blk 425817 1→2 exact0.99=1 ← 1KtUPVwFxqTxHEZ2eA8qJFvNosxYnoecvR (232.2898)
- d1 `196c18490cb63d8267…` blk 425662 2→115 exact0.99=62 ← 1EWKxstzdzmUnLzBgp5VQPApCTQhoT87R4 (134.0095), 1GhLrMNZ3GxEhHQ7DgULSuUv2LyFFzdT9q (0.0293)
- d2 `3c6570a14f5d346744…` blk 425814 2→2 exact0.99=0 ← 13hmmkPcyM8QJBFQYQWZX8ubaG2kMthqLV (0.7120), 18dJX7bfMBhsvvSh4dmJQ3HDkcNHyNfoD5 (232.2898)
- d2 `f2bdf10e7d9bd8c025…` blk 425662 1→2 exact0.99=0 ← 13Lgg7AHaUCgvqz71WWKcA168gQcBcvMWo (135.0085)
- d2 `9bef65929494bfa89d…` blk 425536 2→70 exact0.99=36 ← 1LAQ2xxW6cyR1fAo2pATY6BBHCBq5ENBJS (85.1273), 1E2Rda324Hp34drpYvhTqH27G4NnuNZDDH (0.0309)
- d3 `1df4ecfc1849581b08…` blk 425790 1→2 exact0.99=0 ← 34SkbknSLtsScbkGxkHcxqA3JqAt1s1161 (5761.1000)
- d3 `718b8f18362f7d19e7…` blk 425661 2→2 exact0.99=0 ← 1PtE1gSxnSM6ZCGVVsZUVt6BqAQoXkQG7A (0.7122), 13J1BbWH7o4QH8CUUtvUyHpcpa9gKRZ7o3 (135.0085)
- d3 `cbe76643d5a243b08a…` blk 425536 1→2 exact0.99=0 ← 1NvjojnE57cAqNJN8Mw8cUXu1ziWggrDJ7 (85.7409)
- d3 `032a06497a3bade074…` blk 425408 3→65 exact0.99=35 ← 1E2Rda324Hp34drpYvhTqH27G4NnuNZDDH (0.0399), 1FppD8frNhkUH6tdLXmZi4P6EcV5W5Jpy5 (49.7001)
- d4 `1e90e458f9ca185d26…` blk 425628 1→2 exact0.99=0 ← 34SkbknSLtsScbkGxkHcxqA3JqAt1s1161 (5896.1090)
- d4 `f822ed7aa374357097…` blk 425535 2→2 exact0.99=0 ← 16E9oSVgTcRwDLpGS3FrQqkehjh3wetrZV (0.7125), 13J1BbWH7o4QH8CUUtvUyHpcpa9gKRZ7o3 (85.7409)
- d4 `ee499ea0a8ac1b0bd0…` blk 425408 1→193 exact0.99=76 ← 1QBhnpMisCkee28voVsoMSnRyv65qzqih2 (332.7348)
- d4 `0f58710e917d1cf8e9…` blk 425408 1→177 exact0.99=49 ← 14LHn5Ubb5Zwfu4zrZssCuZMjN3LntWDqN (299.0099)
- d4 `9d90bb0c5d0ae0eb10…` blk 424800 2→90 exact0.99=41 ← 1FppD8frNhkUH6tdLXmZi4P6EcV5W5Jpy5 (3.7030), 1KAW551Yr6WvQtRAnf7kbYuk9iDDibH8F7 (110.3937)
- d5 `3f003e5a7dff9faa90…` blk 425519 1→2 exact0.99=0 ← 34SkbknSLtsScbkGxkHcxqA3JqAt1s1161 (5981.8504)
- d5 `3ae19116d9e1f8ae12…` blk 425405 2→2 exact0.99=0 ← 16kYESgpEGZm6CR16dfxqXv3BgZyeG8Z3u (0.7128), 1C8EMnQREYX5cU4AmKuks9VCEYdgQJNKMU (332.7347)
- d5 `8e3722455eaa2f5696…` blk 425408 1→2 exact0.99=1 ← 1PYQSkte3Dt3HVbjzNPvWGg1J51wNoCoEk (300.0000)
- d5 `e6af66272feabdf97d…` blk 424800 1→146 exact0.99=63 ← 1PYQSkte3Dt3HVbjzNPvWGg1J51wNoCoEk (300.0000)
- d5 `62dde3b7df3def936b…` blk 424800 1→151 exact0.99=79 ← 1QBhnpMisCkee28voVsoMSnRyv65qzqih2 (191.6870)

### Top funded addresses seen on backtrace

| Address | Txs | Funded BTC |
|---------|-----|------------|
| `34SkbknSLtsScbkGxkHcxqA3JqAt1s1161` | 126 | 430367.2198 |
| `1PYQSkte3Dt3HVbjzNPvWGg1J51wNoCoEk` | 4 | 600.0000 |
| `1QBhnpMisCkee28voVsoMSnRyv65qzqih2` | 4 | 524.4218 |
| `1EWKxstzdzmUnLzBgp5VQPApCTQhoT87R4` | 4 | 369.6335 |
| `1C8EMnQREYX5cU4AmKuks9VCEYdgQJNKMU` | 2 | 332.7347 |
| `14LHn5Ubb5Zwfu4zrZssCuZMjN3LntWDqN` | 4 | 299.0589 |
| `1KtUPVwFxqTxHEZ2eA8qJFvNosxYnoecvR` | 4 | 287.7485 |
| `1GhLrMNZ3GxEhHQ7DgULSuUv2LyFFzdT9q` | 4 | 236.6434 |
| `18dJX7bfMBhsvvSh4dmJQ3HDkcNHyNfoD5` | 2 | 232.2898 |
| `1QC6eW3vCWi2AxfckfKnkV6BLDk7JRNLAj` | 4 | 231.3097 |
| `13J1BbWH7o4QH8CUUtvUyHpcpa9gKRZ7o3` | 4 | 220.7494 |
| `1wHjZV2DHrGS1NGfZX15uANB1WMBePKYz` | 4 | 147.7571 |

## Forward sample

- Forward needle hits from busy recipients: **0**

- No puzzle / Aranyn / vanity / OP_RETURN keyword hits in sampled forward txs.

## Verdict

- No research needles (Aranyn hex, watch addrs, puzzles, vanity pubs, trace/[X]/btckeygen keywords) on the backtrace or sampled forward graph.
- Source resolves upstream to P2SH 34SkbknSLtsScbkGxkHcxqA3JqAt1s1161 (~430k BTC lifetime / 126 txs) — custodial consolidation apex.
- Backtrace is a pipeline of similar n*0.99 BTC fan-outs (9 on the 6-hop path), not a one-off puzzle encoding.
- The two seed fan-outs share 52 recipient addresses (repeat customers / service wallets).
- Does not connect to the eight leading-zero vanity pubs or Block1/signer research targets.
