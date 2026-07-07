# Early 50 BTC coinbase — signature harvest & weak-nonce analysis

Harvested on-chain ECDSA signatures from the **29 spent** early coinbase wallets (blocks 1–500 scan).

## Summary

| Metric | Value |
|--------|------:|
| Coinbase wallets | 29 |
| Signatures harvested | **51** |
| Unique signing pubkeys | **40** |
| First-spend signatures | 33 |
| Downstream (UTXO tree) | 18 |
| Consolidation txs (≥2 wallets) | **6** |
| Nonce reuse (same r, same key) | **0** |
| Recovered private keys | **0** |
| Block1 **r** matches | **0** |

**Verdict:** These early miner keys show **no exploitable ECDSA weakness** in harvested data and **no direct link** to Aranyn Block1 **r** or signer **P**. The main new signal is **on-chain clustering**: several coinbases were consolidated by the same entity.

---

## Consolidation clusters (same spend tx)

| Spend block | Wallets merged | Mined blocks |
|------------:|----------------:|--------------|
| **586** | 5 | 268, 417, 431, 442, 450 |
| **1055** | 4 | 439, 465, 473, 493 |
| **130667** | 2 (+29 other inputs) | 78, 361 |
| **1296** | 2 | 320, 461 |
| **130673** | 2 (+39 other inputs) | 372, 413 |
| **1184** | 2 | 394, 433 |

Example mega-consolidation: `5c85ed63469aa9971b5d01063dbb8bcdafd412b2f51a3d24abf2e310c028bbf8` (block **130667**, 31 inputs) merges coinbases **78** and **361** with many unrelated early UTXOs.

**Interpretation:** Many early 50 BTC rewards likely belonged to **one or a few miners** who later swept UTXOs. That does **not** imply those keys equal Block 1 **w** (Block 1 coinbase remains unspent).

---

## Richest signature trees

| Mined block | Signatures | Notes |
|------------:|-----------:|-------|
| **9** | 10 | First payment key `0311db93…` signs 5× (blocks 170–248); Hal Finney-era activity |
| **286** | 10 | Multi-input sweeps at block 546; 4 pubkeys in cluster |
| **329** | 3 | Minor downstream activity |

Block 9 miner key (`0311db93e1dcdb8a…` / `13KiMqUJ7…`) — five signatures, **all distinct r** (no reuse):

| Block | r (prefix) |
|------:|------------|
| 170 | `0x4e45e16932b8af…` |
| 181 | `0x27542a94d6646c…` |
| 182 | `0x1f27e51caeb9a0…` |
| 183 | `0x52ffc1929a2d8b…` |
| 248 | `0xc12a7d54972f26…` |

---

## Weak-nonce tests performed

- **Nonce reuse** (same **r**, same pubkey, different **z**): none → no key recovery
- **Cross-wallet r reuse**: none (after fixing multi-input attribution)
- **Low-bit r/s** (< 240 bits): none flagged
- **r** top bits vs Block1 **r** (`96b538e8…`): **0** matches
- **Lattice / biased-nonce**: not applicable (no bias, ≤10 sigs per pubkey)

---

## Relation to Aranyn puzzle

| Question | Answer |
|----------|--------|
| Do spent early coinbases use Block1 pubkey? | **No** |
| Does any signature reuse Block1 **r**? | **No** |
| Can we recover **w** or **d** from these sigs? | **No** (different keys; no weak nonces) |
| What's useful? | **Cluster map** of early mining; more sigs if deeper UTXO walk |

Block 1 (`12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX`) still has **zero** on-chain signatures.

---

## Tools & files

| File | Role |
|------|------|
| `harvest_early_coinbase_sigs.py` | Address-based harvest + DER/sighash parse |
| `harvest_early_coinbase_graph.py` | Coinbase graph + consolidation finder |
| `harvest_early_coinbase_descendants.py` | UTXO-tree walk (51 sigs) |
| `output/early_coinbase_sig_harvest.json` | Full signature dump + analysis |
| `output/early_coinbase_sig_harvest.log` | Run log |

### Re-run

```bash
python3 harvest_early_coinbase_descendants.py --max-depth 10 --max-nodes 800
```

---

## Next steps (if continuing)

1. **Deeper UTXO walk** (`--max-nodes 3000+`) from consolidation outputs — more signatures, still unlikely to hit Aranyn keys.
2. **Cross-cluster pubkey graph** — are consolidation pubkeys derived from a common root (HD wallet)? Check if output addresses share hash160 prefixes.
3. **Compare block-9 key** to known Satoshi/Finney published keys (external OSINT).
4. **Block 1** remains the only Aranyn path: ECDLP on **0296b538…** or metadata-narrowed kangaroo.
