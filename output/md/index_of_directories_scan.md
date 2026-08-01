# Index of / directories scan

Generated: 2026-07-16T16:29:03.608138+00:00

## Verdict

**No recoverable opportunity** from open `Index of /` directories in this pass.

Listings that advertise `wallet.dat` were **honeypots** or **SEO spam**, not spendable Bitcoin Core wallets.

## Live hit: rpg-club.org (honeypot)

- Listing: `https://www.rpg-club.org/rpg-club.net_2018.sql?C=M;O=A`
- Advertised files:
  - `wallet.dat` — 22,183,271 bytes (description `/root/rpg_bitcoin/wallet.dat`)
  - `wallet.zip` — 9,453,910 bytes (description `/root/bkp/wallet.zip`)
  - `rpg-club.net_2018.sql` — ~32 TB listed size
- **File reality (probed this session):**
  - `wallet.dat` bytes `0..15` = `7b0d0a20…` → ASCII `{\r\n    "addr_his` (**JSON**, not Berkeley DB)
  - `wallet.zip` `Content-Type: image/jpeg`, length **100,413** (not a zip)
- Classification: **FAKE_HONEYPOT**

## Real Index of (unrelated)

`https://www.siue.edu/its/email/BACKUP/` — genuine Apache listing, but only an old `email.shtml.*` backup. **No wallet files.**

## SERP pages checked

| URL | Real Index of? | Notes |
|-----|----------------|-------|
| `https://tis.edu.tj/dp8kh/parent-directory-wallet.html` | — | error: <urlopen error [Errno -2] Name or service not know |
| `http://dujeschi.com/ndxca/index-of-wallet-dat.html` | — | error: <urlopen error [Errno -2] Name or service not know |
| `https://adventureswitheve.co.uk/g3rexa/wallet-dat-88kb.html` | — | error: <urlopen error [Errno 104] Connection reset by pee |
| `http://printhere.us/wp-content/uploads/2021/01/0p9nsqpif/intitle-index-of-bitcoin.html` | — | error: <urlopen error [Errno -2] Name or service not know |
| `https://hnhkd.jeepleasing.de/pages/parent-directory-wallet.html` | — | error: <urlopen error [Errno -2] Name or service not know |
| `https://www.siue.edu/its/email/BACKUP/` | True | Apache listing; title='Index of /its/email/BACKUP' |
| `https://bayes.wustl.edu/backup/` | — | error: HTTP Error 403: Forbidden |

## Why Index-of wallet hunts usually fail

1. **Honeypots** plant fake `wallet.dat` to fingerprint scanners / deliver malware.
2. **SEO spam** ranks pages titled “Index of wallet.dat” that are not real directory listings.
3. A genuine leaked `wallet.dat` is usually **encrypted**; no passphrase ⇒ no instant spend.
4. Pastebin “key dumps” / directory.io sequential keys are already swept (see `old_bitcoin_sites_scan`).

## Scope limits

- No internet-wide masscan for `/wallet.dat`.
- No password cracking of third-party wallet files.
- No attempts to spend third-party funds.

## Related

- `output/old_bitcoin_sites_scan.md`
- `output/weak_entropy_repos.md`

Machine-readable: `output/index_of_directories_scan.json`

