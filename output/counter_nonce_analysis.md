# Counter / related-nonce attacks vs our harvested signatures

Your explanation is **correct**. This doc maps it to the early-coinbase signature harvest.

## Why counters fail (summary)

| Failure mode | What attacker sees | Result |
|--------------|-------------------|--------|
| **Trivial k** (k=1,2,3…) | r = x(k·G) is guessable | `d = (s·k − z) / r` instantly |
| **Linear counter** (k₂ = k₁ + 1) | Two sigs, known Δk | Algebra → k₁ → private key |
| **Reset / reuse** | Same r twice | `k = (z₁−z₂)/(s₁−s₂)` → private key |

RFC 6979 exists because humans and counters fail both **uniqueness** and **unpredictability**.

## Tests on our early coinbase signatures (51 sigs, 40 pubkeys)

| Attack tested | Result |
|---------------|--------|
| k ∈ {1 … 200,000} matches r | **0 hits** |
| Nonce reuse (same r, same key) | **0 pairs** |
| Affine related k₂ = k₁ + Δ, Δ ∈ [−50, 50] | **0 verified key recoveries** |
| ECDSA weakness harvest (115 sigs in deep scan) | **0 critical** |

**Conclusion:** Early miner keys we sampled did **not** use obvious counter nonces. Funds are not recoverable via these attacks from harvested data.

### Pubkeys with multiple signatures (best candidates for counter/reuse)

| Pubkey (prefix) | Sigs | Mined block | Notes |
|-----------------|-----:|-------------|-------|
| `0311db93…` | 5 | 9 | Block 9 / first payment; all distinct r |
| `026a0765…` | 4 | 286 | Consolidation cluster |
| `034a656f…` | 3 | 286 | Same era sweeps |

Even these active keys show **no** reuse and **no** small-k r values.

## R-puzzle irony (your point)

If someone builds an R-puzzle with **k = 1** (or any guessable k):

1. Attacker computes r = x(k·G)
2. Finds output locked to that r
3. Solves puzzle / recovers funds before the creator

**Our range metadata does not change this** — it narrows private-key search for ECDLP, not nonce guessing on published signatures.

## What *would* be recoverable

If we **found** on-chain signatures with:

- **Reuse** → immediate key recovery (any balance on that pubkey)
- **Counter / affine nonces** → recovery from 2+ txs same key
- **Biased k** (many sigs) → lattice (Breitner–Heninger class)

→ Scan continues to focus on **more signatures per pubkey** (deep address history, consolidation mega-txs).

## Recovery priority (unchanged)

1. Nonce reuse / related-nonce (if found) — **instant**
2. Puzzle #71 / #135 with our **range windows** — bounded kangaroo
3. Unspent 50 BTC coinbases — full ECDLP (~2^128), no sig shortcut
