#!/usr/bin/env python3
"""Resolve scanner hits back to funded addresses, and reject type collisions.

The scan index (``build_loyce_index.py``) stores bare 20-byte hash160s, so it
cannot distinguish a hash160 that is a *public key* hash (P2PKH, P2WPKH) from
one that is a *redeem script* hash (P2SH). A scanner therefore reports a hit
whenever its derived pubkey hash equals some funded address's 20 bytes, even
when those bytes were a script hash -- in which case knowing the private key
does not spend the funds, since the spender must exhibit a script preimage.

This tool takes hit records, works out which address string the index row
actually came from, and labels each hit:

  spendable   the key controls the funded output
  collision   the 20 bytes are a redeem script hash; the key is irrelevant
  unfunded    no funded address in the dump has those bytes

It also attaches the balance, so results can be reported in satoshis rather
than in hit counts.

Usage:
    python3 verify_scan_hits.py DUMP.tsv.gz hits.jsonl [hits2.jsonl ...]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from build_loyce_index import ALPHABET, CHARSET, _polymod

# Which funded address types a given scanner variant can actually spend.
SPENDABLE_BY_VARIANT = {
    "comp": {"p2pkh", "p2wpkh"},
    "uncomp": {"p2pkh"},
    "p2sh": {"p2sh"},
}


def b58check(version: int, payload: bytes) -> str:
    body = bytes([version]) + payload
    body += hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4]
    number = int.from_bytes(body, "big")
    out = ""
    while number:
        number, rem = divmod(number, 58)
        out = ALPHABET[rem] + out
    return "1" * (len(body) - len(body.lstrip(b"\x00"))) + out


def bech32_p2wpkh(payload: bytes) -> str:
    data = [0]
    acc = bits = 0
    for byte in payload:
        acc = (acc << 8) | byte
        bits += 8
        while bits >= 5:
            bits -= 5
            data.append((acc >> bits) & 31)
    if bits:
        data.append((acc << (5 - bits)) & 31)
    hrp = "bc"
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    poly = _polymod(expanded + data + [0] * 6) ^ 1
    data += [(poly >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in data)


def candidate_addresses(h160: bytes) -> dict[str, str]:
    """Every funded address string that would index to these 20 bytes."""
    return {
        "p2pkh": b58check(0x00, h160),
        "p2sh": b58check(0x05, h160),
        "p2wpkh": bech32_p2wpkh(h160),
    }


def load_hits(paths: list[Path]) -> list[dict]:
    hits = []
    for path in paths:
        for line in path.read_text().splitlines():
            if line.strip():
                hits.append(json.loads(line))
    return hits


def lookup_balances(dump: Path, wanted: set[str]) -> dict[str, int]:
    """One pass over the dump; it is far too large to hold in memory."""
    found: dict[str, int] = {}
    opener = gzip.open if dump.suffix == ".gz" else open
    with opener(dump, "rt") as handle:
        for line in handle:
            address, _, rest = line.partition("\t")
            if address in wanted:
                found[address] = int(rest.strip() or 0)
                if len(found) == len(wanted):
                    break
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", type=Path, help="address<TAB>balance dump the index was built from")
    parser.add_argument("hits", type=Path, nargs="+", help="scanner hit files (JSONL)")
    parser.add_argument("--json", action="store_true", help="emit JSONL instead of a table")
    args = parser.parse_args()

    hits = load_hits(args.hits)
    if not hits:
        print("no hits to verify")
        return

    candidates = {hit["hash160_hex"]: candidate_addresses(bytes.fromhex(hit["hash160_hex"])) for hit in hits}
    wanted = {addr for by_type in candidates.values() for addr in by_type.values()}
    balances = lookup_balances(args.dump, wanted)

    rows = []
    for hit in hits:
        by_type = candidates[hit["hash160_hex"]]
        funded = {kind: balances[addr] for kind, addr in by_type.items() if addr in balances}
        variant = hit.get("variant", "comp")
        spendable = {k: v for k, v in funded.items() if k in SPENDABLE_BY_VARIANT[variant]}
        if spendable:
            status, kind = "spendable", next(iter(spendable))
        elif funded:
            status, kind = "collision", next(iter(funded))
        else:
            status, kind = "unfunded", variant
        rows.append(
            {
                **hit,
                "funded_address": by_type[kind] if funded else None,
                "funded_type": kind if funded else None,
                "balance_sat": funded.get(kind, 0),
                "status": status,
            }
        )

    rows.sort(key=lambda r: (r["status"] != "spendable", -r["balance_sat"]))
    if args.json:
        for row in rows:
            print(json.dumps(row))
    else:
        print(f"{'status':<10} {'variant':<7} {'balance_sat':>14}  {'tag':<22} address")
        for row in rows:
            tag = str(row.get("k", row.get("seed", "")))
            print(
                f"{row['status']:<10} {row['variant']:<7} {row['balance_sat']:>14}  {tag:<22} "
                f"{row['funded_address'] or row['address']}"
            )
        total = sum(r["balance_sat"] for r in rows if r["status"] == "spendable")
        print(f"\n{len(rows)} hits, {sum(r['status'] == 'spendable' for r in rows)} spendable, {total} sat recoverable")


if __name__ == "__main__":
    main()
