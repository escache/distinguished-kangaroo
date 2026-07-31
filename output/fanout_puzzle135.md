# Puzzle #135 fanout + TX payload audit (Esplora)

## Is there data in the TX?

### #135 sweep (`81753543…`, block 959946) — **no payload**

No OP_RETURN, no nulldata, no witness, no unusual scripts. It is a vanilla
P2PKH consolidation:

| Field | Value |
| --- | --- |
| version | 2 |
| locktime | **959945** (= tip − 1) |
| RBF | yes (`sequence = 0xfffffffd` on all 3 inputs) |
| fee | 48,500 sats |
| size / weight | 485 / 1940 |
| outputs | 1× P2PKH → `1Prestige…` |

Each input scriptsig is the standard `<DER-sig> <compressed-pubkey>`:

```
pubkey = 02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16
```

That is the known on-chain pubkey for puzzle #135 (matches `data/puzzle_targets.csv`).
Three distinct ECDSA signatures (one per UTXO); nothing else in the scriptsigs.

### Next-day leftover dust (`840d3ed5…`, block 960138) — **no payload either**

Swept three leftover dust UTXOs (600 + 600 + 2208 sats) from the #135 address to:

`bc1q8742wwqvxhfaxpahe23a9ggr3lflutq9fds4fr`

Same pubkey in the scriptsigs. That bech32 is a busy dust-collector (369 txs) —
not the solver's cold path. Ignore for money-flow.

### Prestige itself — **no OP_RETURN on money moves**

The #130→Prestige and Prestige→hub spends are also clean P2PKH/P2SH with
locktime = tip−1. Prestige *was* spam-dusted on 2024-09-24 by a 36-output vanity
message tx (`69888f5e…`) whose outputs spell things like `1This…`, `1Scam…`,
`1Fraud…`, `1Hacker…`, `1Fucko…`, `1Donat…` — third-party graffiti, not the solver.

---

## OP_RETURNs that *do* touch the older cluster

These are **inbound dust / taunts** onto the cold wallet (or spam onto the hub),
not messages authored by the solver's consolidations.

| When | On | ASCII |
| --- | --- | --- |
| 2025-02-23 | cold `bc1qrvyn8…` | `a6m5s5p6w4l5r5a5w7b3g3w6` |
| 2026-04-29 | cold `bc1qrvyn8…` | `Why don't you spend? You have no ideas? Can I get 1 for development?` |
| 2024-05-12 | hub `3Emiwzxme…` (spam) | `Please donate any BTC @ 1HELPAKUTA4n4YdpYQSEK2Rhot6ZnL5P8Y . #HELPAKUTA` |

The HELPAKUTA one is a 201-output tip-jar spam that happened to include the hub
among hundreds of famous addresses. The other two are people poking the
unspent ~26.7 BTC cold wallet.

`a6m5s5p6w4l5r5a5w7b3g3w6` looks like a share-code / passphrase string (24 chars,
lowercase+digits). It arrived as a 10k-sat dust tip from `1LMvk8iEA5Hw6vPUXr7YCKjZCy5JwiBKx9`,
not from the solver.

---

## Money path (unchanged, confirmed)

```
#135 ──2026-07-28──► 1Prestige…                 ~13.4996 BTC  LIVE
#130 ──2024-09-23──► 1Prestige… ──2024-09-24──► 3Emiwzxme… ─┐
#125 ──2023-07-09──► 3Emiwzxme… ─────────────────────────────┼─2024-11-13─►
#120 ──2023-02-27──► 3Emiwzxme… ─────────────────────────────┘
                                                              │
                                                              ▼
                                              bc1q0fm3… (1-block hop)
                                                              │
                                                              ▼
                                              bc1qrvyn8teh3nalcq4dlnq4plskuuvncjpku76mka
                                                              ~26.6998 BTC  LIVE
```

Cold wallet has **never spent**. Only received dust/taunts since Nov 2024.

## What the TX metadata *does* say

Across the solver's own spends (#120/#125/#130/#135 and consolidations):

- **locktime = previous block height** almost always (anti-fee-sniping)
- **RBF enabled** on the #135 sweep and the final bech32 hop
- **90% / 9% / 1% UTXO split** of the puzzle bounty before sweeping
  (#135: `12.15 + 1.215 + 0.135`; same shape on #125/#130)
- Destination style shift: P2PKH vanity (`1Prestige`) for the prize, then P2SH
  hub, then native bech32 cold storage — no further movement

No memo, no commitment scheme, no hash in an OP_RETURN from the solver.

## Reproduce

```bash
PYTHONPATH=. python3 research/chain/fanout_puzzle135.py --depth 3 --max-addr 35
```

Artifacts: this file + `output/fanout_puzzle135.json`.
