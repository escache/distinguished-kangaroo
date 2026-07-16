# Old Bitcoin sites scan (live + Wayback)

Generated: 2026-07-16 — live tip-jar balances via mempool.space; pages via Wayback CDX / `id_` captures.

Focus: tip jars, key generators, and **btcparser.com** — do any published addresses present a *key recovery* opportunity?

## Verdict

**No recoverable opportunity from these sites.**

- **btcparser.com** publishes **no tip/donation address** (live or 2020 archive). It is a whale / sleeping-wallet *intel* service (~64k monitored dormant addresses belonging to others), not a keygen or tip jar.
- Historic tip jars (bitaddress, 1btc.org, btckeygen, bip32.org) still hold BTC, but keys are controlled by site operators / translators — not published.
- bitaddress.org embeds **19 example WIFs** in page JS; addresses derived from those keys that ever received funds are **all spent** (0 open BTC).

## Site inventory

| Site | Archive / live | Tip / watch address | Balance (BTC) | Recovery angle |
|------|----------------|---------------------|--------------:|----------------|
| **btcparser.com** | live + 2020 Wayback | *(none)* | — | Monitors others’ dormant wallets; email only |
| **bitaddress.org** | Wayback 2013–2015 | `1NiNja1bUmhSoTXozBRBEtR8LeF9TGbZBN` | **36.67692909** | Project donation — operator key |
| bitaddress translators | same HTML footer | `1BfXayW2…`, `1JGnkKH7…`, `1LwaSNTZ…`, `1EWPcmYm…` | ~0.10 combined | Translator tips — not demo keys |
| **1btc.org** (tip jar) | known + repo scan | `1BTCorgHwCg6u2YSAWKgS17qUad6kHmtQW` | **0.96710707** | Public tip jar; prior scan unrelated to Aranyn |
| 1btc.org (2014–2016 page) | Wayback | `17tRW48RsZdhhDDqpzCZXhBzFqSy9u5ZHa` | 0 | Never used |
| **btckeygen.com** | live + 2019 Wayback | `1SoDn3auKHVwmQKRaBgkPk2hMmXzCMcPw` | **0.00523454** | Visual keygen tip; campaign thematic only |
| **bip32.org** | Wayback 2014 | `1NXvAo6tDoSxAqsrcNQ5PPJJM87gR4dHr7` | **0.01950651** | Site tip |
| brainwallet.org | Wayback 2012 | *(no tip in capture)* | — | Dead tool class; weak-phrase hunting separate |
| brainwallet.io | Wayback | `1G65KRrVxRw4FM8bHuiBia2CqChTeEHWuS` | 0 (was funded) | Spent |

## Published demo WIFs (bitaddress.org)

19 WIF strings embedded in archived bitaddress JS (examples / UI fixtures). Derived compressed+uncompressed P2PKH:

| Status | Count | Open BTC |
|--------|------:|---------:|
| Ever funded | 7 | — |
| Still funded | **0** | **0** |

Example ever-funded (all swept): `12iocUth…`, `1Cnz9ULj…`, `1Jscj8AL…`, etc.

## btcparser.com specifically

- Product: BTCparser1/2/3 bots (sleeping wallets ≥10 BTC, ≥200 BTC/block, ≥1000 BTC/100-blocks).
- Contacts: `web@btcparser.com` only — **no donate address** in live HTML or Wayback 2020/2020-12 captures.
- “Parser addresses” = **monitored dormant early-holder UTXOs**, not keys the site owns. Same hardness class as unspent early coinbases (~full ECDLP / owner still holds key).

## What this does *not* unlock

Balance on a tip jar ≠ recoverable funds. Without a published private key, nonce reuse, or weak-entropy path to that specific tip address, these balances are **not** research targets in the ECDLP / Milk Sad sense.

Closest adjacent work remains: broader Milk Sad / Randstorm enumeration, or GPU kangaroo on bounded puzzle ranges — not tip-jar scraping.

## Sources

- Live: `https://btcparser.com/`, `https://btckeygen.com/`
- Wayback CDX: `bitaddress.org`, `brainwallet.org`, `1btc.org`, `bip32.org`, `btcparser.com`, `btckeygen.com`
- Chain: mempool.space address API (2026-07-16)
- Prior repo: `output/btcorg_scan.md`, `output/weak_entropy_repos.md`
