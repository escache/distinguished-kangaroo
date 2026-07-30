# Puzzle #135 fanout (Esplora)

Queried via `research.chain.multi_esplora.MultiEsplora` (mempool.space /
blockstream.info / emzy / ninja / bitaroo).

## Money path

```
puzzle #135  16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v   (empty)
        │  2026-07-28  block 959946
        │  tx 817535430c600810…   13.49951500 BTC
        ▼
1Prestige1zSYorBdz94KA2UbJW3hYLTn4              balance ≈ 13.49963937 BTC  ← LIVE
```

The #135 coins are still sitting on `1Prestige…`. They have not been moved again.

That same vanity address previously received and forwarded earlier puzzle
solves. The older trail:

```
puzzle #120  17s2b9ksz5y7abUm92cHwG8jEPCzK3dLnT
        │  2023-02-27  → 1.19995381 BTC
        ▼
puzzle #125  1PXAyUB8ZoH3WD8n5zoAthYjN15yN5CVq5
        │  2023-07-09  → 12.49990340 BTC
        ▼
3Emiwzxme7Mrj4d89uqohXNncnRM15YESs              (P2SH hub, now empty)
        ▲
puzzle #130  1Fo65aKq8s8iquMt6weF1rku1moWVEd5Ua
        │  2024-09-23  → 1Prestige  12.99999680 BTC
        │  2024-09-24  → 3Emiwzxme… 12.99995900 BTC
        │
        │  2024-11-13  block 870137
        │  consolidate 26.69960114 BTC
        ▼
bc1q0fm3tkmhel9vuvq4fzpv6mq3nx2shqsmpc65pf     (one-block hop)
        │  2024-11-13  block 870138
        ▼
bc1qrvyn8teh3nalcq4dlnq4plskuuvncjpku76mka     balance ≈ 26.69984758 BTC  ← LIVE
```

So two live sinks share the same operator:

| Address | Holds | Source |
| --- | ---: | --- |
| `1Prestige1zSYorBdz94KA2UbJW3hYLTn4` | **13.49963937** | puzzle **#135** (2026-07-28) |
| `bc1qrvyn8teh3nalcq4dlnq4plskuuvncjpku76mka` | **26.69984758** | puzzles **#120 + #125 + #130** (via `3Emiwzxme…`) |

## Seed sweep detail

`817535430c600810080662dd425a2e335f771effd950d28fc443bce4a92fa812`
block **959946** · 2026-07-28 08:20 UTC · fee 48,500 sats

| Dir | Address | BTC |
| --- | --- | ---: |
| IN | `16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v` **puzzle #135** | 12.15000000 |
| IN | same | 0.13500000 |
| IN | same | 1.21500000 |
| OUT | `1Prestige1zSYorBdz94KA2UbJW3hYLTn4` | **13.49951500** |

Note the input split `12.15 + 1.215 + 0.135 = 13.5` — same 90%/9%/1% pattern as
the #130 and #125 sweeps into this cluster.

## Prestige history (≥ 0.01 BTC)

| When | Tx | Event |
| --- | --- | --- |
| 2024-09-23 | `91ec88f5…` | **#130 → Prestige** 12.99999680 |
| 2024-09-24 | `56a7f43c…` | Prestige → `3Emiwzxme…` 12.99995900 |
| 2026-07-28 | `81753543…` | **#135 → Prestige** 13.49951500 (unspent) |

Dust / tip txs on Prestige (2024-09-23..24) are ignored here.

## Why this matters for the open Profanity branch

[`cursor/profanity-offset-grind-8a23`](https://github.com/escache/distinguished-kangaroo/pull/81)
already targets exactly `1Prestige1zSYorBdz94KA2UbJW3hYLTn4`. The #135 coins are
on that address right now. The cold wallet
`bc1qrvyn8teh3nalcq4dlnq4plskuuvncjpku76mka` is the 2024 consolidation of the same
solver's earlier prizes — a second watch target if Prestige ever moves again.

## Reproduce

```bash
PYTHONPATH=. python3 research/chain/fanout_puzzle135.py --depth 3 --max-addr 35
```

Artifacts: `output/fanout_puzzle135.json`, this file.
