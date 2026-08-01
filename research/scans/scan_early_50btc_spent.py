#!/usr/bin/env python3
"""Scan early coinbase blocks for 50 BTC outputs and whether they were spent."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

BASE = "https://mempool.space/api"
P2PK_RE = re.compile(r"41(04[0-9a-f]{128}|02[0-9a-f]{64}|03[0-9a-f]{64})ac", re.I)


def fetch(url: str, retries: int = 5) -> bytes:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "early-50btc-scan/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)
    raise RuntimeError("unreachable")


def get_json(url: str):
    return json.loads(fetch(url))


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def p2pkh(pub_compressed: str) -> str:
    h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub_compressed)).digest())
    versioned = b"\x00" + h160
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    payload = versioned + checksum
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return alphabet[0] * pad + "".join(reversed(chars))


def script_hex(vout: dict) -> str:
    return vout.get("scriptpubkey_hex") or vout.get("scriptpubkey") or ""


def pub_from_vout(vout: dict) -> tuple[str | None, str | None]:
    m = P2PK_RE.search(script_hex(vout))
    if not m:
        return None, None
    raw = m.group(1).lower()
    if raw.startswith("04"):
        x = raw[2:66]
        y = int(raw[66:130], 16)
        c = ("02" if y % 2 == 0 else "03") + x
        return c, p2pkh(c)
    return raw, p2pkh(raw)


def block_hash(height: int, cache: dict[int, str]) -> str:
    if height not in cache:
        cache[height] = fetch(f"{BASE}/block-height/{height}").decode().strip()
    return cache[height]


def scan(start: int, end: int, delay: float = 0.08) -> dict:
    bh_cache: dict[int, str] = {}
    spent: list[dict] = []
    unspent: list[dict] = []
    errors: list[list] = []

    for height in range(start, end + 1):
        try:
            h = block_hash(height, bh_cache)
            tx = get_json(f"{BASE}/block/{h}/txs/0")[0]
            v0 = tx["vout"][0]
            if v0.get("value") != 5_000_000_000:
                continue
            pub, addr = pub_from_vout(v0)
            os0 = get_json(f"{BASE}/tx/{tx['txid']}/outspend/0")
            entry = {
                "block": height,
                "coinbase_txid": tx["txid"],
                "p2pkh_address": addr,
                "pubkey_compressed": pub,
                "spent": bool(os0.get("spent")),
            }
            if os0.get("spent"):
                entry["spent_txid"] = os0.get("txid")
                spent.append(entry)
            else:
                unspent.append(entry)
            time.sleep(delay)
        except Exception as exc:
            errors.append([height, str(exc)])

    return {
        "summary": {
            "scanned_blocks": f"{start}-{end}",
            "spent_count": len(spent),
            "unspent_count": len(unspent),
            "spent_blocks": [e["block"] for e in spent],
            "first_spent_block": min((e["block"] for e in spent), default=None),
        },
        "spent": spent,
        "unspent": unspent,
        "errors": errors,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=500)
    p.add_argument("-o", "--output", type=Path, default=Path("output/early_50btc_spent_scan.json"))
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data = scan(args.start, args.end)
    args.output.write_text(json.dumps(data, indent=2))
    print(json.dumps(data["summary"], indent=2))


if __name__ == "__main__":
    main()
