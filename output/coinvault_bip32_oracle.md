# CoinVault / BIP32 + mask oracle

## What was added

- `kangaroo_solver/bip32.py` — dependency-free BIP32 (CoinCore / BIP-0032 compatible)
  plus the creator mask `k = 2**(n-1) + (child & (2**(n-1)-1))`
- `analyze_creator_generator.py --coinvault` — scores catalog seeds across paths:
  - CoinVault signing style `m/n`, `m/n-1`, `m/n'`
  - `m/0/n`, `m/0'/n`
  - Electrum-like `m/0'/0/n`, `m/0'/1/n`
  - BIP44 receive/change
- Seed materials per catalog entry: raw / SHA256 / Electrum PBKDF2 / BIP39 PBKDF2

## Result (default + creator-adjacent seeds)

No Perfect Fit. No significant (`n >= 16`) hits.

Tiny-tier matches (`n ≤ 7`) appear at the rate expected under the uniform-null
model and do not extrapolate to later known keys (75…130).

Self-check: a synthetic wallet generated with `m/n` + mask is recovered as
PERFECT by the same oracle (`tests/test_bip32_coinvault.py`).

## Run

```bash
python3 analyze_creator_generator.py --coinvault
python3 analyze_creator_generator.py --coinvault --lore
python3 analyze_creator_generator.py --coinvault --seed 'your-hypothesis'
python3 -m pytest -q tests/test_bip32_coinvault.py
```
