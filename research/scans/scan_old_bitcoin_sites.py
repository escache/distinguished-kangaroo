#!/usr/bin/env python3
"""Expanded historic Bitcoin tip-jar / published-demo-key scan.

Avoids Wayback CDX (often 403). Uses:
  - curated tip/donate addresses from known projects
  - direct live page fetches
  - known Wayback id_ snapshot URLs
  - GitHub raw READMEs

Writes output/old_bitcoin_sites_scan.{md,json}
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul

ROOT = Path(__file__).resolve().parents[2]
OUT_MD = ROOT / "output" / "old_bitcoin_sites_scan.md"
OUT_JSON = ROOT / "output" / "old_bitcoin_sites_scan.json"

UA = {"User-Agent": "Mozilla/5.0 distinguished-kangaroo-research/1.2"}
ADDR_RE = re.compile(
    r"\b(1[1-9A-HJ-NP-Za-km-z]{25,34}|3[1-9A-HJ-NP-Za-km-z]{25,34}|bc1[ac-hj-np-z02-9]{11,71})\b"
)
WIF_RE = re.compile(r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,52}\b")
ALPH = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

# Curated tip / donate addresses (label -> address). Expand beyond prior scan.
CURATED_TIPS: dict[str, str] = {
    "bitaddress.org project": "1NiNja1bUmhSoTXozBRBEtR8LeF9TGbZBN",
    "1btc.org tip jar": "1BTCorgHwCg6u2YSAWKgS17qUad6kHmtQW",
    "btckeygen.com": "1SoDn3auKHVwmQKRaBgkPk2hMmXzCMcPw",
    "bip32.org": "1NXvAo6tDoSxAqsrcNQ5PPJJM87gR4dHr7",
    "1btc.org 2014 page": "17tRW48RsZdhhDDqpzCZXhBzFqSy9u5ZHa",
    "wikileaks historic": "1HB5XMLmzFVj8ALj6mfBsbifRoD4miY36v",
    "ecdsa.org widgets demo": "1NrVe3iENN3nJRCH4gaDwa1xBM1Gw3ddLB",
    "brainwallet.io tip?": "1G65KRrVxRw4FM8bHuiBia2CqChTeEHWuS",
    # Org / historic tips (validated Base58Check)
    "Internet Archive donate": "1Archive1n2C579dMsAu3iC6tWzuQJz8dN",
    "Free Software Foundation": "1PC9aZC4hNX2rmmrt7uHTfYAS3hRbph4UN",
    "burn address (unspendable)": "1111111111111111111114oLvT2",
    "coinb.in tip": "33tht1bKDgZVxb39MnZsWa8oxHXHvUYE4G",
    "torproject donate (bc1)": "bc1qtt04zfgjxg7lpqhk9vk8hnmnwf88ucwww5arsd",
    "bitcoin.org donate (bc1)": "bc1qp6ejw8ptj9l9pkscmlf8fhhkrrjeawgpyjvtq8",
}

# Pages to scrape for additional addresses / WIFs (live + known Wayback).
SCRAPE_URLS: list[tuple[str, str]] = [
    ("btckeygen live", "https://btckeygen.com/"),
    ("bitaddress github readme", "https://raw.githubusercontent.com/pointbiz/bitaddress.org/master/README"),
    ("bitaddress github readme.md", "https://raw.githubusercontent.com/pointbiz/bitaddress.org/master/README.md"),
    ("bitaddress wayback 2015", "https://web.archive.org/web/20150801000000id_/https://www.bitaddress.org/"),
    ("bitaddress wayback 2013", "https://web.archive.org/web/20130420062533id_/http://bitaddress.org/"),
    ("bitcoinpaperwallet github", "https://raw.githubusercontent.com/adv0r/bitcoinpaperwallet/master/README.md"),
    ("coinb.in github", "https://raw.githubusercontent.com/OutCast3k/coinbin/master/README.md"),
    ("coinb.in live", "https://coinb.in/"),
    ("iancoleman bip39", "https://github.com/iancoleman/bip39/raw/master/readme.md"),
    ("walletgenerator github", "https://raw.githubusercontent.com/MichaelMure/WalletGenerator.net/master/README.md"),
    ("brainwallet github", "https://raw.githubusercontent.com/brainwallet/brainwallet.github.io/master/README.md"),
    ("segwitaddress github", "https://raw.githubusercontent.com/sgornick/segwitaddress.org/master/README.md"),
    ("electrum donate page", "https://electrum.org/#donation"),
    ("electrum.org", "https://electrum.org/"),
    ("bitcoin.org about", "https://bitcoin.org/en/about-us"),
    ("torproject cryptocurrency", "https://www.torproject.org/donate/donate-options/"),
    ("torservers", "https://www.torservers.net/donate.html"),
    ("fsf donate", "https://www.fsf.org/about/ways-to-donate/"),
    ("archive.org donate", "https://archive.org/donate/cryptocurrency"),
    ("dogecoin.com", "https://dogecoin.com/"),
    ("litecoin.org", "https://litecoin.org/"),
    ("namecoin", "https://www.namecoin.org/"),
    ("casascius", "https://casascius.com/"),
    ("1btc.org wayback 2014", "https://web.archive.org/web/20140331184119id_/http://1btc.org/"),
    ("1btc.org wayback 2011", "https://web.archive.org/web/20110620214639id_/http://1btc.org/"),
    ("bip32 wayback", "https://web.archive.org/web/20140124180355id_/http://bip32.org/"),
    ("brainwallet.io wayback", "https://web.archive.org/web/20150101000000id_/https://brainwallet.io/"),
    ("btcparser live", "https://btcparser.com/"),
    ("greenaddress github", "https://raw.githubusercontent.com/greenaddress/WalletClient/master/README.md"),
    ("copay bitpay", "https://raw.githubusercontent.com/bitpay/copay/master/README.md"),
    ("mycelium", "https://wallet.mycelium.com/"),
    ("keys.lol", "https://keys.lol/"),
    ("directory.io wayback", "https://web.archive.org/web/20130901000000id_/http://directory.io/"),
    ("gobittest", "https://gobittest.appspot.com/"),
    ("strongcoin", "https://www.strongcoin.com/"),
    ("multibit", "https://multibit.org/"),
    ("bitcoinarmory", "https://www.bitcoinarmory.com/"),
]


def log(msg: str) -> None:
    print(msg, flush=True)


def sleep(s: float = 0.3) -> None:
    time.sleep(s)


def get_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def b58decode(s: str) -> bytes:
    n = 0
    for c in s.encode():
        n = n * 58 + ALPH.index(c)
    h = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    pad = len(s) - len(s.lstrip("1"))
    return b"\x00" * pad + h


def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    out = b""
    while n:
        n, r = divmod(n, 58)
        out = bytes([ALPH[r]]) + out
    pad = len(b) - len(b.lstrip(b"\x00"))
    return (b"1" * pad + out).decode()


def hash160(b: bytes) -> bytes:
    return hashlib.new("ripemd160", hashlib.sha256(b).digest()).digest()


def p2pkh(pubkey: bytes) -> str:
    vh = b"\x00" + hash160(pubkey)
    chk = hashlib.sha256(hashlib.sha256(vh).digest()).digest()[:4]
    return b58encode(vh + chk)


def valid_addr(a: str) -> bool:
    if a.startswith("bc1"):
        return 14 <= len(a) <= 90 and a.isalnum()
    if not (26 <= len(a) <= 35):
        return False
    try:
        raw = b58decode(a)
    except Exception:
        return False
    if len(raw) < 25:
        return False
    payload, chk = raw[:-4], raw[-4:]
    return hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] == chk


def decode_wif(w: str) -> int:
    raw = b58decode(w)
    payload, chk = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != chk:
        raise ValueError("bad wif")
    if payload[0] == 0x80 and len(payload) == 33:
        return int.from_bytes(payload[1:33], "big")
    if payload[0] == 0x80 and len(payload) == 34 and payload[-1] == 0x01:
        return int.from_bytes(payload[1:33], "big")
    raise ValueError("bad wif type")


def addrs_from_wif(w: str) -> list[str]:
    d = decode_wif(w)
    if d == 0:
        return []
    pt = scalar_mul(d)
    if not pt:
        return []
    x, y = pt
    pubs = [
        bytes.fromhex(compress_pubkey(pt)),
        b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big"),
    ]
    return [p2pkh(p) for p in pubs]


def fetch_balance(addr: str, retries: int = 4) -> dict:
    last: Exception | None = None
    for i in range(retries):
        try:
            data = json.loads(get_text(f"https://mempool.space/api/address/{addr}", timeout=25))
            cs = data["chain_stats"]
            funded = cs["funded_txo_sum"]
            spent = cs["spent_txo_sum"]
            return {
                "address": addr,
                "funded_btc": funded / 1e8,
                "spent_btc": spent / 1e8,
                "balance_btc": (funded - spent) / 1e8,
                "tx_count": cs["tx_count"],
            }
        except Exception as e:  # noqa: BLE001
            last = e
            sleep(1.0 * (i + 1))
    raise RuntimeError(str(last))


def extract(html: str) -> tuple[list[str], list[str]]:
    addrs = sorted({a for a in ADDR_RE.findall(html) if valid_addr(a)})
    wifs = []
    for w in sorted(set(WIF_RE.findall(html))):
        try:
            decode_wif(w)
            wifs.append(w)
        except Exception:
            continue
    return addrs, wifs


def main() -> None:
    generated = datetime.now(timezone.utc).isoformat()
    log(f"[{generated}] expanded old-bitcoin-sites scan v1.2")

    tip_sources: dict[str, list[str]] = {}
    for label, addr in CURATED_TIPS.items():
        if valid_addr(addr):
            tip_sources.setdefault(addr, []).append(f"curated:{label}")
        else:
            log(f"skip invalid curated: {label} ({addr})")

    all_wifs: dict[str, list[str]] = {}
    scrape_summary = []

    for label, url in SCRAPE_URLS:
        try:
            html = get_text(url)
            addrs, wifs = extract(html)
            for a in addrs[:40]:
                tip_sources.setdefault(a, []).append(f"scrape:{label}")
            for w in wifs:
                all_wifs.setdefault(w, []).append(label)
            scrape_summary.append(
                {"label": label, "url": url, "addrs": len(addrs), "wifs": len(wifs), "ok": True}
            )
            log(f"OK {label}: {len(addrs)} addrs, {len(wifs)} wifs")
        except Exception as e:  # noqa: BLE001
            scrape_summary.append(
                {"label": label, "url": url, "addrs": 0, "wifs": 0, "ok": False, "error": str(e)}
            )
            log(f"-- {label}: {e}")
        sleep(0.35)

    # Prefer curated + P2PKH tips for balance checks; cap scrape noise.
    curated_addrs = [a for a, srcs in tip_sources.items() if any(s.startswith("curated:") for s in srcs)]
    scraped = [a for a in tip_sources if a not in curated_addrs]
    scraped.sort(key=lambda a: (0 if a.startswith("1") else 1, a))
    to_check = curated_addrs + scraped[:70]
    log(f"\nBalance-checking {len(to_check)} addresses…")

    balances = []
    for a in to_check:
        try:
            b = fetch_balance(a)
            b["sources"] = tip_sources.get(a, [])[:6]
            balances.append(b)
            if b["funded_btc"] > 0:
                log(
                    f"  {a} bal={b['balance_btc']:.8f} funded={b['funded_btc']:.8f} "
                    f"txs={b['tx_count']}"
                )
        except Exception as e:  # noqa: BLE001
            balances.append({"address": a, "error": str(e), "sources": tip_sources.get(a, [])[:6]})
        sleep(0.35)

    log(f"\nChecking {len(all_wifs)} published WIFs…")
    wif_hits = []
    seen: set[str] = set()
    for w, srcs in sorted(all_wifs.items()):
        try:
            addrs = addrs_from_wif(w)
        except Exception:
            continue
        for a in addrs:
            if a in seen:
                continue
            seen.add(a)
            try:
                b = fetch_balance(a)
            except Exception:
                continue
            if b["funded_btc"] > 0:
                row = {
                    "address": a,
                    "balance_btc": b["balance_btc"],
                    "funded_btc": b["funded_btc"],
                    "tx_count": b["tx_count"],
                    "wif_prefix": w[:12] + "…",
                    "sources": srcs[:3],
                    "open": b["balance_btc"] > 0,
                }
                wif_hits.append(row)
                log(f"  {'OPEN' if row['open'] else 'spent'} {a} bal={b['balance_btc']:.8f}")
            sleep(0.3)

    open_wif = [h for h in wif_hits if h["open"]]
    open_tips = [
        b for b in balances if "error" not in b and b.get("balance_btc", 0) > 0
    ]
    open_tips.sort(key=lambda x: -x["balance_btc"])

    # Classify recoverable: only published-WIF open balances
    recoverable = open_wif[:]

    payload = {
        "generated_at": generated,
        "verdict": (
            "open_demo_wif_funds" if recoverable else "no_recoverable_opportunity"
        ),
        "pages_scraped": len(SCRAPE_URLS),
        "pages_ok": sum(1 for s in scrape_summary if s["ok"]),
        "tip_jars_checked": len(balances),
        "tip_jars_with_balance": [
            {
                "address": b["address"],
                "balance_btc": b["balance_btc"],
                "funded_btc": b["funded_btc"],
                "tx_count": b["tx_count"],
                "sources": b.get("sources", []),
                "recoverable": False,
            }
            for b in open_tips
        ],
        "published_wifs": {
            "count": len(all_wifs),
            "derived_addrs_checked": len(seen),
            "ever_funded": len(wif_hits),
            "open_balance_btc": sum(h["balance_btc"] for h in open_wif),
            "open": open_wif,
            "spent_funded_sample": [h for h in wif_hits if not h["open"]][:30],
        },
        "recoverable_open": recoverable,
        "btcparser": {
            "donation_address": None,
            "note": "No tip address found in live scrape",
        },
        "scrape_summary": scrape_summary,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n")
    log(f"wrote {OUT_JSON}")

    lines = [
        "# Old Bitcoin sites scan (expanded)",
        "",
        f"Generated: {generated}",
        "",
        "Method: curated tip list + live/GitHub/known-Wayback page scrapes (no CDX).",
        "Balances via mempool.space.",
        "",
        "## Verdict",
        "",
    ]
    if recoverable:
        lines += [
            f"**{len(recoverable)} published-demo-WIF address(es) still hold funds** "
            f"({payload['published_wifs']['open_balance_btc']:.8f} BTC).",
            "",
        ]
    else:
        lines += [
            "**No recoverable opportunity** from the expanded sweep.",
            "",
            "- Tip jars with balance are operator-controlled (keys not published).",
            "- All ever-funded addresses from embedded demo WIFs are spent.",
            "- **btcparser.com**: still no donation address.",
            "",
        ]

    lines += [
        "## Coverage",
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Pages scraped | {len(SCRAPE_URLS)} |",
        f"| Pages OK | {payload['pages_ok']} |",
        f"| Addrs balance-checked | {len(balances)} |",
        f"| Open tip/candidate balances | {len(open_tips)} |",
        f"| Unique published WIFs | {len(all_wifs)} |",
        f"| Demo-WIF addrs checked | {len(seen)} |",
        f"| Demo-WIF ever funded | {len(wif_hits)} |",
        f"| Demo-WIF still open | {len(open_wif)} |",
        "",
        "## Open balances (tip jars / page addresses — not recoverable)",
        "",
        "| Balance BTC | Address | Sources |",
        "|------------:|---------|---------|",
    ]
    for b in open_tips[:50]:
        src = "; ".join(b.get("sources", [])[:2])[:90]
        lines.append(f"| {b['balance_btc']:.8f} | `{b['address']}` | {src} |")

    lines += [
        "",
        "## Published demo WIFs",
        "",
        f"Open BTC: **{payload['published_wifs']['open_balance_btc']:.8f}**",
        "",
    ]
    if open_wif:
        lines += ["| Balance BTC | Address | Source |", "|------------:|---------|--------|"]
        for h in open_wif:
            lines.append(
                f"| {h['balance_btc']:.8f} | `{h['address']}` | {h['sources'][0]} |"
            )
    else:
        lines.append("No open balances on published demo WIFs.")
        if wif_hits:
            lines += ["", "Ever-funded (spent) sample:", ""]
            for h in [x for x in wif_hits if not x["open"]][:15]:
                lines.append(
                    f"- `{h['address']}` funded={h['funded_btc']:.8f} ({h['sources'][0]})"
                )

    lines += [
        "",
        "## Pages scraped",
        "",
        "| Label | OK | Addrs | WIFs |",
        "|-------|---:|------:|-----:|",
    ]
    for s in scrape_summary:
        lines.append(
            f"| {s['label']} | {1 if s['ok'] else 0} | {s['addrs']} | {s['wifs']} |"
        )

    lines += [
        "",
        "## Notes",
        "",
        "- Tip-jar balance ≠ key recovery.",
        "- Generator pages embed example WIFs; only checksum-valid WIFs were derived.",
        "- Curated vanity guesses that fail Base58Check are skipped.",
        "",
        "Regenerate:",
        "",
        "```bash",
        "PYTHONPATH=. python3 research/scans/scan_old_bitcoin_sites.py",
        "```",
        "",
        "Machine-readable: `output/old_bitcoin_sites_scan.json`",
        "",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD}")
    log(
        f"DONE verdict={payload['verdict']} open_tips={len(open_tips)} "
        f"open_wif_btc={payload['published_wifs']['open_balance_btc']:.8f}"
    )


if __name__ == "__main__":
    main()
