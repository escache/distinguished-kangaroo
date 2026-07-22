# Old Bitcoin sites scan (expanded)

Generated: 2026-07-16T16:06:58.016442+00:00

Method: curated tip list + live/GitHub/known-Wayback page scrapes (CDX avoided — rate-limited 403).
Also checked embedded demo WIFs from bitaddress.org and sequential keys from directory.io.

## Verdict

**No recoverable opportunity** from the expanded sweep.

- Tip jars with balance are operator-controlled (or burn addresses).
- bitaddress demo WIFs + directory.io sequential keys: **165** ever-funded derived addrs, **0** BTC still open.
- **btcparser.com**: no donation address.

## Coverage

| Metric | Value |
|--------|------:|
| Published WIFs checked | 147 |
| Derived addrs checked | 280 |
| Demo/seq keys ever funded | 165 |
| Demo/seq keys still open | 0 |
| Unique open tip/page balances | 17 |

## Open tip / page balances (not key-recoverable)

| Balance BTC | Address | Label | Notes |
|------------:|---------|-------|-------|
| 808.27169148 | `1111111111111111111114oLvT2` | burn 1xxx…oLvT2 | BURN / unspendable |
| 36.67692909 | `1NiNja1bUmhSoTXozBRBEtR8LeF9TGbZBN` | bitaddress.org | operator tip |
| 2.05302353 | `1PC9aZC4hNX2rmmrt7uHTfYAS3hRbph4UN` | FSF (page) | operator tip |
| 0.96710707 | `1BTCorgHwCg6u2YSAWKgS17qUad6kHmtQW` | 1btc.org | operator tip |
| 0.40000000 | `1NrVe3iENN3nJRCH4gaDwa1xBM1Gw3ddLB` | ecdsa.org demo | operator tip |
| 0.25076227 | `1Archive1n2C579dMsAu3iC6tWzuQJz8dN` | Internet Archive | operator tip |
| 0.20015565 | `1HB5XMLmzFVj8ALj6mfBsbifRoD4miY36v` | wikileaks historic | operator tip |
| 0.12929655 | `33tht1bKDgZVxb39MnZsWa8oxHXHvUYE4G` | coinb.in#0 | operator tip |
| 0.07391000 | `1BfXayW2vrj6uRpoZg3nR8rMEckLpGmaiL` | bitaddress ZH translator | operator tip |
| 0.06301040 | `bc1qtt04zfgjxg7lpqhk9vk8hnmnwf88ucwww5arsd` | tor#0 | operator tip |
| 0.05614307 | `1G5Tjyznf4hmWoStygje9h2u1Y7rFBjtmS` | gobittest/sample | operator tip |
| 0.02260038 | `1JGnkKH7gJhTyAz9r47nugFM8sdrUENpJi` | bitaddress RU translator | operator tip |
| 0.01950651 | `1NXvAo6tDoSxAqsrcNQ5PPJJM87gR4dHr7` | bip32.org | operator tip |
| 0.01331352 | `bc1qp6ejw8ptj9l9pkscmlf8fhhkrrjeawgpyjvtq8` | bitcoin.org#0 | operator tip |
| 0.00523454 | `1SoDn3auKHVwmQKRaBgkPk2hMmXzCMcPw` | btckeygen | operator tip |
| 0.00397006 | `1EWPcmYmU8MamRUYMFWQa1r7A2Tskz78t5` | bitaddress DE translator | operator tip |
| 0.00268229 | `1LwaSNTZ7xAagYKyE68gT5iqX1DmPnmJmy` | bitaddress PT translator | operator tip |

## Published demo / sequential WIFs

Open BTC: **0.00000000**

Ever-funded spent: **165** (directory.io low keys + bitaddress fixtures).

## Notable non-opportunities

| Item | Why not recoverable |
|------|---------------------|
| `1111111111111111111114oLvT2` (~808 BTC) | Known burn / unspendable |
| bitaddress `1NiNja1b…` (~36.7 BTC) | Project donation; key not published |
| FSF `1PC9aZC4…` (~2.05 BTC) | Org donate wallet |
| 1btc.org / btckeygen / bip32 / coinb.in tips | Operator tip jars |
| Archive.org / Tor / bitcoin.org donate addrs | Org wallets |
| btcparser.com | No tip address; monitors others’ dormant UTXOs |
| directory.io keys | Novelty sequential privkeys; long since swept |

## Sources scraped

- bitaddress.org Wayback 2013/2015 + GitHub README
- directory.io Wayback 2013 (128 sequential WIFs on page)
- btckeygen.com, coinb.in, namecoin.org
- donate pages: Tor, FSF, Archive.org, bitcoin.org
- btcparser.com (0 addresses)

Regenerate: `PYTHONPATH=. python3 research/scans/scan_old_bitcoin_sites.py`

Machine-readable: `output/old_bitcoin_sites_scan.json`

