# BIP32 mask · chain-code wall · GLV

Diagram first — then the reproducible probe.

## Diagram

![Bitcoin Puzzle — mask, chain-code wall, GLV](../figures/fig_bip32_mask_chaincode_glv.svg)

Source: [`papers/figures/fig_bip32_mask_chaincode_glv.svg`](../figures/fig_bip32_mask_chaincode_glv.svg)

```mermaid
flowchart LR
  subgraph W["1. Deterministic wallet"]
    S[seed] --> M["master key + chain code"]
    M --> C["w1…w160 consecutive children"]
  end

  subgraph MASK["2. Difficulty mask"]
    C --> K["kn = 2^(n-1) | (wn &amp; (2^(n-1)-1))"]
  end

  subgraph P["3. Puzzle key on-chain"]
    K --> A["address = hash(kn·G)"]
    A --> L["solved ⇒ wn mod 2^(n-1)"]
  end

  L -.->|HMAC one-way| X["seed / chain code / siblings blocked"]
  K --> G["GLV: k = k1 + λ·k2 — only #130 nontrivial"]
```

## What the figure claims

1. **Wallet** — consecutive deterministic children (creator’s description).
2. **Mask** — keep lower \(n-1\) bits, force bit \(n-1\) to 1, drop the rest.
3. **Recoverable** — from a solved puzzle, exact `wallet_key_n mod 2^(n-1)`.
4. **Wall** — BIP32 chain code stays behind HMAC-SHA512; known limbs do not unlock siblings.
5. **GLV** — hexagonal CM / Eisenstein lattice; 81/82 solved scalars have \(k_2=0\); only #130 splits nontrivially. Not a cardioid.

## Reproduce the numbers

```bash
python3 research/analysis/analyze_bip32_glv.py \
  --solved data/known_puzzle_keys.txt \
  # or: --puzzle-table /path/to/BTC-Solved-Unsolved.txt
```

Default input: ships a minimal parser for the roadhero-style `start:end | … | SOLVED | pub | priv` table, or the repo’s known-key list when present.

## Verdict (short)

| Recoverable from known set | Not recoverable alone |
|----------------------------|------------------------|
| Lower limbs \(w_n \bmod 2^{n-1}\) | Master seed |
| “Distinct keys” confirmation | Chain code (~2²⁵⁶) |
| GLV split of masked \(k_n\) (speed only) | Unsolved siblings / parent key |

Remaining routes: seed/brainwallet hit that matches all limbs, or per-range brute / kangaroo.
