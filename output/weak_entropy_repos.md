# Weak entropy wallet generation — GitHub repo scan

Generated: 2026-07-07T16:58:00.689049+00:00

## Summary

| Metric | Value |
|--------|------:|
| Repos scanned (curated) | 14 |
| Repos with pattern hits | 10 |
| Critical weak-RNG repos | 14 |
| Live GitHub search repos | 0 |

## Critical repos (verified weak entropy for wallet keys)

### [libbitcoin/libbitcoin-explorer](https://github.com/libbitcoin/libbitcoin-explorer)

- **Weak method:** bx seed: std::mt19937 seeded with 32-bit system time
- **Reference:** CVE-2023-39910
- **Scanned ref:** `v3.6.0`
- **Verified clone:** yes
- **Pattern hits:**
  - `src/utility.cpp:79` — pseudo_random_fill() for wallet seed bytes: `pseudo_random_fill(seed);`

### [libbitcoin/libbitcoin-system](https://github.com/libbitcoin/libbitcoin-system)

- **Weak method:** pseudo_random.cpp — MT19937 implementation
- **Reference:** CVE-2023-39910
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `include/bitcoin/system/crypto/pseudo_random.hpp:32` — Mersenne Twister MT19937 + time seed: `/// secure pseudo random sequence generator (mt19937). There is no source of`

### [trustwallet/wallet-core](https://github.com/trustwallet/wallet-core)

- **Weak method:** MT19937 with 32-bit seed in browser extension builds
- **Reference:** CVE-2023-31290
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `tests/chains/Solana/TWWalletConnectSolana.cpp:19` — PCG family PRNG (non-CSPRNG default): `const auto payload = R"({"transaction":"AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA`
  - `tests/chains/Litecoin/TWLitecoinTests.cpp:69` — PCG family PRNG (non-CSPRNG default): `assertStringsEqual(zprv, "zprvAeCuQd5okFvvK1oeAQEPtgtPd5feXtcmszyCDK8HUPob28R79tUgtpCga79KgtDkUBn72A`

### [edwardstock/bip3x](https://github.com/edwardstock/bip3x)

- **Weak method:** Windows/MinGW: mt19937+time; default: PCG (non-CSPRNG)
- **Reference:** Milk Sad update #4
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `include/bip3x/details/PCGRand.hpp:11` — PCG family PRNG (non-CSPRNG default): `#ifndef BIP39_PCGRandRAND_H`
  - `include/bip3x/details/PCGRand.hpp:12` — PCG family PRNG (non-CSPRNG default): `#define BIP39_PCGRandRAND_H`
  - `include/bip3x/details/PCGRand.hpp:17` — PCG family PRNG (non-CSPRNG default): `class PCGRand {`
  - `include/bip3x/details/PCGRand.hpp:29` — PCG family PRNG (non-CSPRNG default): `PCGRand()`
  - `include/bip3x/details/PCGRand.hpp:32` — PCG family PRNG (non-CSPRNG default): `explicit PCGRand(std::random_device& rd) {`
  - `include/bip3x/details/PCGRand.hpp:69` — PCG family PRNG (non-CSPRNG default): `//bool operator!=(PCGRand const &lhs, PCGRand const &rhs) {`
  - `include/bip3x/details/PCGRand.hpp:69` — PCG family PRNG (non-CSPRNG default): `//bool operator!=(PCGRand const &lhs, PCGRand const &rhs) {`
  - `include/bip3x/details/PCGRand.hpp:74` — PCG family PRNG (non-CSPRNG default): `#endif //BIP39_PCGRandRAND_H`

### [coinhelper/PHPCoinAddress](https://github.com/coinhelper/PHPCoinAddress)

- **Weak method:** mt_rand() loop fills 32-byte private key
- **Reference:** Milk Sad update #17
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `PHPCoinAddress.php:240` — PHP mt_rand() for private key bytes: `for ($i = 0; $i < 32; $i++) { $privBin .= chr(mt_rand(0, $i ? 0xff : 0xfe)); }`

### [coinables/Bitcoin-NoAPI-Shopping-Cart](https://github.com/coinables/Bitcoin-NoAPI-Shopping-Cart)

- **Weak method:** Depends on vulnerable PHPCoinAddress
- **Reference:** Milk Sad update #17
- **Scanned ref:** `main`
- **Verified clone:** yes

### [bitcoinjs/bitcoinjs-lib](https://github.com/bitcoinjs/bitcoinjs-lib)

- **Weak method:** v≤0.1.3: JSBN SecureRandom fed by Math.random()
- **Reference:** Randstorm
- **Scanned ref:** `0.1.3`
- **Verified clone:** yes
- **Pattern hits:**
  - `src/jsbn/rng.js:36` — JavaScript Math.random() in wallet/key path: `while(rng_pptr < rng_psize) {  // extract some randomness from Math.random()`
  - `src/jsbn/rng.js:37` — JavaScript Math.random() in wallet/key path: `t = Math.floor(65536 * Math.random());`

### [kyledrake/coinpunk](https://github.com/kyledrake/coinpunk)

- **Weak method:** Embedded BitcoinJS v0.1.3 RNG
- **Reference:** Randstorm
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `public/js/all.js:2` — JavaScript Math.random() in wallet/key path: `}}var m=this.selectBestPatterns();return qrcode.orderBestPatterns(m),new FinderPatternInfo(m)}}funct`
  - `public/js/all.js:2` — JavaScript Math.random() in wallet/key path: `}}var m=this.selectBestPatterns();return qrcode.orderBestPatterns(m),new FinderPatternInfo(m)}}funct`
  - `public/js/all.js:2` — JavaScript Math.random() in wallet/key path: `}}var m=this.selectBestPatterns();return qrcode.orderBestPatterns(m),new FinderPatternInfo(m)}}funct`
  - `public/js/all.js:5` — JavaScript Math.random() in wallet/key path: `};if(!a.support.transition)return f.call(this);var g=a.camelCase(["scroll",e].join("-"));this.$eleme`
  - `public/js/all.js:6` — JavaScript Math.random() in wallet/key path: `var c=a[b];return x.isFunction(c)?c.call(a):c},x.mixin=function(a){y(x.functions(a),function(b){var `
  - `public/js/all.js:7` — JavaScript Math.random() in wallet/key path: `},popState:function(){var a=!Path.history.initial.popped&&location.href==Path.history.initial.URL;Pa`
  - `public/js/all.js:7` — JavaScript Math.random() in wallet/key path: `},popState:function(){var a=!Path.history.initial.popped&&location.href==Path.history.initial.URL;Pa`
  - `public/js/lib/jquery.js:2589` — JavaScript Math.random() in wallet/key path: `dirrunsUnique = (dirruns += contextBackup == null ? 1 : Math.random() || 0.1);`

### [bitwiseshiftleft/sjcl](https://github.com/bitwiseshiftleft/sjcl)

- **Weak method:** Early versions used Math.random()
- **Reference:** Randstorm / SJCL issues
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `sjcl.js:39` — JavaScript Math.random() in wallet/key path: `sjcl.prng.prototype={randomWords:function(a,b){var c=[],d;d=this.isReady(b);var e;if(d===this.u)thro`
  - `core/random.js:370` — JavaScript Math.random() in wallet/key path: `reseedData.push(Math.random()*0x100000000|0);`

### [blockchain/unused-My-Wallet](https://github.com/blockchain/unused-My-Wallet)

- **Weak method:** Math.random() mixed into wallet RNG (legacy)
- **Reference:** blockchain/My-Wallet PR #96
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `signer.js:1452` — JavaScript Math.random() in wallet/key path: `sendTx.addOutput(new Bitcoin.Address(addresses_used[Math.floor(Math.random() * addresses_used.length`
  - `jquery.js:2360` — JavaScript Math.random() in wallet/key path: `dirrunsUnique = (dirruns += contextBackup == null ? 1 : Math.random() || 0.1),`
  - `bitcoinjs.js:3103` — JavaScript Math.random() in wallet/key path: `for (var ii = 0; ii < rng_psize/2; ++ii) {  // extract some randomness from Math.random()`
  - `bitcoinjs.js:3104` — JavaScript Math.random() in wallet/key path: `rng_seed_int(65536 * Math.random(), 16);`
  - `signer.min.js:1` — JavaScript Math.random() in wallet/key path: `function exceptionToString(b){var a="";for(var c in b){a+="property: "+c+" value: ["+b[c]+"]\n"}retu`
  - `bitcoinjs.min.js:1` — JavaScript Math.random() in wallet/key path: `var base64map="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";if(typeof window=="`
  - `bitcoinjs.min.js:5` — JavaScript Math.random() in wallet/key path: `(function(a){var l=a.pad={};function c(r,t){var u=r._blocksize*4;var s=u-t.length%u;return s}var d=f`
  - `bitcoinjs.min.js:5` — JavaScript Math.random() in wallet/key path: `(function(a){var l=a.pad={};function c(r,t){var u=r._blocksize*4;var s=u-t.length%u;return s}var d=f`

### [cake-tech/cake_wallet](https://github.com/cake-tech/cake_wallet)

- **Weak method:** Dart Random() instead of Random.secure() in randomBytes()
- **Reference:** Cake Wallet PSA 2021, Milk Sad update #9
- **Scanned ref:** `main`
- **Verified clone:** yes
- **Pattern hits:**
  - `cw_core/lib/generate_name.dart:11` — Dart Random() without Random.secure(): `final randomThing = Random();`
  - `lib/bitcoin/cw_bitcoin.dart:196` — Dart Random() without Random.secure(): `final sk = ECPrivate.random();`
  - `lib/entities/wallet_manager.dart:38` — Dart Random() without Random.secure(): `return Random().nextInt(100000).toString();`
  - `lib/view_model/wallet_seed_view_model.dart:100` — Dart Random() without Random.secure(): `final random = Random();`
  - `lib/view_model/monero_account_list/monero_account_edit_or_create_view_model.dart:59` — Dart Random() without Random.secure(): `.withGradient(gradients[Random().nextInt(gradients.length)]))`
  - `cw_zcash/lib/src/pending_zcash_transaction.dart:65` — Dart Random() without Random.secure(): `id: Random().nextInt(pow(2, 32).toInt()),`

### [Multibit-Legacy/multibit-hd](https://github.com/Multibit-Legacy/multibit-hd)

- **Weak method:** Beta 7: 64-byte BIP39 seed passed as entropy (API misuse)
- **Reference:** issue #445
- **Scanned ref:** `main`
- **Verified clone:** yes

### [trezor/trezor-crypto](https://github.com/trezor/trezor-crypto)

- **Weak method:** MINSTD_RAND0 when misused by consumers (Trust Wallet iOS)
- **Reference:** CVE-2024-23660
- **Scanned ref:** `main`
- **Verified clone:** yes

### [bitcoin-wallet/bitcoin-wallet](https://github.com/bitcoin-wallet/bitcoin-wallet)

- **Weak method:** Pre-fix: Android SecureRandom (CVE-2013-7372); patched to /dev/urandom
- **Reference:** CVE-2013-7372
- **Scanned ref:** `main`
- **Note:** Historical platform bug; wallet later fixed.
- **Verified clone:** yes

## Randstorm-affected products (2011–2015, BitcoinJS ≤0.1.3)

These services used the vulnerable JS stack; not all have public repos:

- BitAddress
- BitCore/BitPay
- BitGo
- Blockchain.com
- Blocktrail
- BrainWallet
- CoinKite
- CoinPunk
- Dark Wallet
- DecentralBank
- Block.io
- EI8HT
- GreenAddress/Blockstream Green
- QuickCoin
- Robocoin
- Skyhook ATM

## Methodology

1. Curated list from Milk Sad, Randstorm/Unciphered, and CVE disclosures
2. Shallow git clone + regex scan for weak PRNG patterns near wallet code
3. Optional `gh search code` when API quota allows (10 req/min)

Patterns: MT19937, PHP mt_rand, Math.random, Dart Random(), MINSTD/LCG, PCG, libc rand().

Machine-readable: `output/weak_entropy_repos.json`