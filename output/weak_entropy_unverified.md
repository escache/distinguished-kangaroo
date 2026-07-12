# Unverified weak-entropy wallet repos

Repos suspected of weak wallet entropy that are **not yet confirmed** by automated pattern scan, or where disclosure exists but code evidence is missing on the scanned ref.

Generated from disclosure research + candidate clone scans (2026-07-07).

---

## Tier 1 — Disclosed vulnerable, clone OK, no pattern hit

These are in the curated list and cloned successfully, but the scanner found **no smoking-gun line** on the scanned ref (often because the bug is historical, in a dependency, or uses a pattern we don't match).

| Repo | Alleged weakness | Why unverified |
|------|------------------|----------------|
| [coinables/Bitcoin-NoAPI-Shopping-Cart](https://github.com/coinables/Bitcoin-NoAPI-Shopping-Cart) | Uses PHPCoinAddress | Vuln is in **dependency**, not in-repo PHP; README acknowledges losses |
| [Multibit-Legacy/multibit-hd](https://github.com/Multibit-Legacy/multibit-hd) | Beta 7 seed-as-entropy (#445) | Bug is API misuse (`DeterministicSeed(entropy)`); current `main` may include post-fix paths — needs tag `beta7` scan |
| [trezor/trezor-crypto](https://github.com/trezor/trezor-crypto) | MINSTD_RAND0 misuse (CVE-2024-23660) | **Repo is a redirect stub** — no source to scan; flaw was in Trust Wallet iOS consumer |
| [bitcoin-wallet/bitcoin-wallet](https://github.com/bitcoin-wallet/bitcoin-wallet) | Android SHA1PRNG (CVE-2013-7372) | Platform bug; current code uses `SecureRandom` + `/dev/urandom` — historical only |

---

## Tier 2 — Randstorm / Milk Sad candidates (not in curated scan)

Public GitHub repos linked to disclosed products; **cloned but not pattern-confirmed** for wallet key generation.

| Repo | Product / link | Scan result | Status |
|------|----------------|-------------|--------|
| [bitpay/bitcore](https://github.com/bitpay/bitcore) | BitCore (BitPay) — Randstorm list | `getPseudoRandomBuffer()` uses `Math.random()` but **wallet keys use `getRandomBuffer()` → `crypto.getRandomValues`** | Likely safe on current `main`; historical risk unknown |
| [Blockstream/green_android](https://github.com/Blockstream/green_android) | GreenAddress — Randstorm list | No weak-RNG patterns in wallet code on `main` | Unverified for 2011–2015 builds |
| [Blockstream/green_ios](https://github.com/Blockstream/green_ios) | GreenAddress iOS | No weak patterns on `main` | Same |
| [blockchain/My-Wallet-V3](https://github.com/blockchain/My-Wallet-V3) | Blockchain.com wallet core | No `Math.random` in key path on `main` | Supersedes legacy `unused-My-Wallet` |
| [blockchain/My-Wallet-V3-Frontend](https://github.com/blockchain/My-Wallet-V3-Frontend) | Blockchain.com frontend | `Math.random` only in UI helpers (did-you-know, recovery phrase shuffle) | Not wallet entropy |
| [iancoleman/bip39](https://github.com/iancoleman/bip39) | Popular BIP39 tool | Mnemonic gen uses **`crypto.getRandomValues`** (`index.js`, `jsbip39.js`) | Appears safe; bundled libs contain `Math.random` in non-wallet paths |
| [FuzzyBearBTC/PHPCoinAddress](https://github.com/FuzzyBearBTC/PHPCoinAddress) | PHPCoinAddress fork | **`openssl_random_pseudo_bytes(32)`** replaces `mt_rand` loop | Claimed fix — unverified in production deployments |
| [spesmilo/electrum](https://github.com/spesmilo/electrum) | Electrum pre-BIP39 era | No weak PRNG patterns on current `main` | Pre-2014 derivation weakness needs **historical tag** scan |
| [btcsuite/btcd](https://github.com/btcsuite/btcd) | Bitcoin full node | No wallet-key weak patterns | Node software, not a wallet generator |

---

## Tier 3 — Disclosed products, no scannable public repo

From [Unciphered Randstorm](https://www.unciphered.com/disclosure-of-vulnerable-bitcoin-wallet-library-2/) and [Milk Sad](https://milksad.info/). These may have used BitcoinJS ≤0.1.3 or similar, but **no GitHub repo confirmed** (or repo deleted):

| Product | Notes |
|---------|-------|
| BitAddress | Web tool; repo unclear / multiple forks |
| BitGo | Commercial; `bitgo/bitgo-js` not found |
| CoinKite | Hardware pivot; old web wallet repo unavailable |
| BrainWallet | Dead |
| Dark Wallet | Dead / redirected |
| DecentralBank | Dead |
| Block.io / Dogechain.info | Commercial |
| EI8HT, QuickCoin, Robocoin, Skyhook ATM | Dead |
| Blocktrail | Acquired / redirected |
| `zamgo/PHPCoinAddress` | **Deleted** — fork at `coinhelper/PHPCoinAddress` (verified) |

---

## Tier 4 — Needs historical ref scan

Vulnerability may only appear on **old tags**, not `main`:

| Repo | Tag to scan | Expected weakness |
|------|-------------|-------------------|
| `Multibit-Legacy/multibit-hd` | Beta 7 (~pre-Mar 2015) | 64-byte seed passed as entropy |
| `cake-tech/cake_wallet` | pre-`v4.1.7` (2021) | `Random()` in `randomBytes()` |
| `trustwallet/wallet-core` | `3.1.0` (browser ext WASM) | MT19937 32-bit seed |
| `bitcoinjs/bitcoinjs-lib` | `0.1.3` | ✅ **verified** — `rng.js` Math.random |
| `libbitcoin/libbitcoin-explorer` | `v3.6.0` | ✅ **verified** — `pseudo_random_fill` |

---

## Next steps to verify

```bash
# Scan a specific vulnerable tag
python3 scan_weak_entropy_repos.py --clone-dir /tmp/weak-entropy-scan

# Broader discovery (when GitHub code-search quota resets)
python3 scan_weak_entropy_repos.py --live-search
```

To verify Tier 1/2 repos: add them to `CURATED_REPOS` with the correct `tag` and re-run.
