# Puzzle #110 trace relay — extended follow

**Blocks:** 603346–603355 (Nov 2019)  
**Sender:** `1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K`

## Relay chain (22 hops, depth 0→10)

| Depth | From | To | Block | Message |
|------:|------|-----|------:|---------|
| 0 | `1A9pD…` | `12JzYkk…` (#110) | 603346 | `Public key as private key trace [X]` |
| 0 | `1A9pD…` | `14qmni…` | 603346 | `This is public key as private key trace [X]` |
| 1 | `14qmni…` | `1HyEW8…` | 603347 | trace [X] |
| 2 | `1HyEW8…` | `12ye1w…` | 603347 | trace [X] |
| 3 | `12ye1w…` | `1CzUBk…` | 603347 | trace [X] |
| 4 | `1CzUBk…` | `19hwLB…` | 603347 | trace [X] |
| 5 | `19hwLB…` | `1Mrqat…` | 603347 | trace [X] |
| 6 | `1Mrqat…` | `1B35gns…` | 603348 | trace [X] |
| 7 | `1B35gns…` | `14u27u…` | 603348 | trace [X] |
| 8 | `14u27u…` | `15TvvTi…` | 603355 | trace [X] |
| 9 | `15TvvTi…` | `1EfvU2…` | 603355 | trace [X] |
| 10 | `1EfvU2…` | *(terminal)* | 603355 | trace [X] |

**Terminal:** `1EfvU2wDvytQTQsgexWBiRZQpjukfUXLqJ` — only 2 txs, no further relay.

## Two OP_RETURNs to puzzle #110

| Block | Tx | OP_RETURN | Pay to #110 |
|------:|----|-----------|-------------|
| 603346 | `03217c5f…` | `Public key as private key trace [X]` | 997 sats |
| 603355 | `b0a92ea5…` | `<<< Good luck to everybody reading this >>>` | 1636 sats |

The **Good luck** tx is funded from relay terminal `1EfvU2…` (5500 sats in). Same tx also pays 999 sats dust to three unrelated addresses (`1HL7bAs…`, `1GbU7mQ…`, `1P4ym7C…`) — **not** puzzle addresses.

## Cluster scan (blocks 603346–603355)

| Check | Result |
|-------|--------|
| Puzzle touches (relay) | **#110 only** (2 payments) |
| Other puzzle addresses | **0** |
| Block 1 / signer watch addrs | **0** |
| Aranyn hex (r, trailing) | **0** |
| OP_RETURN messages in window | 24 (all `trace [X]` except Good luck) |

## Interpretation

- Relay is a **closed 10-hop fan** ending at `1EfvU2…`; no continuation past block 603355.
- `#110` is the **only** puzzle-tier endpoint — bookends the campaign (trace [X] at start, Good luck at end).
- `[X]` still maps to Block 1 coinbase x-coordinate `0x96b538…`; math path unchanged: solve `w·G = R`, then `d = (s·w − z)·r⁻¹`.
- No on-chain link from this cluster to Block 1 donation addr, signer addr, or trailing-138 hex.
