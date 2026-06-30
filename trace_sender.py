#!/usr/bin/env python3
"""Follow 1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K and the [X] trace message relay chain."""

from __future__ import annotations

import argparse
import csv
import json
import urllib.request
from pathlib import Path

BASE = "https://mempool.space/api"
SENDER = "1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K"
OUT = Path("output/trace_sender_cluster.json")


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "trace-sender/1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def decode_op_return(script_hex: str) -> bytes | None:
    h = (script_hex or "").lower()
    if not h.startswith("6a"):
        return None
    rest = h[2:]
    chunks: list[bytes] = []
    i = 0
    while i < len(rest):
        op = int(rest[i : i + 2], 16)
        i += 2
        if op == 0:
            chunks.append(b"")
        elif op <= 0x4B:
            ln = op
            chunks.append(bytes.fromhex(rest[i : i + ln * 2]))
            i += ln * 2
        elif op == 0x4C:
            ln = int(rest[i : i + 2], 16)
            i += 2
            chunks.append(bytes.fromhex(rest[i : i + ln * 2]))
            i += ln * 2
        else:
            break
    return b"".join(chunks)


def load_puzzle_addrs() -> dict[str, int]:
    path = Path(__file__).resolve().parent / "data" / "puzzle_targets.csv"
    out: dict[str, int] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out[row["address"]] = int(row["bits"])
    return out


def follow_relay(start: str, max_depth: int = 8, max_block: int = 603360) -> list[dict]:
    puzzles = load_puzzle_addrs()
    seen: set[str] = set()
    chain: list[dict] = []
    queue: list[tuple[str, int]] = [(start, 0)]

    while queue:
        addr, depth = queue.pop(0)
        if addr in seen or depth > max_depth:
            continue
        seen.add(addr)
        for tx in get_json(f"{BASE}/address/{addr}/txs"):
            full = get_json(f"{BASE}/tx/{tx['txid']}")
            bh = full.get("status", {}).get("block_height")
            if bh and bh > max_block:
                continue
            for vo in full["vout"]:
                payload = decode_op_return(vo.get("scriptpubkey", ""))
                if not payload or b"trace [X]" not in payload:
                    continue
                text = payload.decode("utf-8", errors="replace")
                recipients = [
                    v.get("scriptpubkey_address")
                    for v in full["vout"]
                    if v.get("scriptpubkey_address") and v.get("scriptpubkey_address") != addr
                ]
                nxt = recipients[0] if recipients else None
                chain.append(
                    {
                        "depth": depth,
                        "from": addr,
                        "to": nxt,
                        "txid": tx["txid"],
                        "block": bh,
                        "text": text,
                        "puzzle": puzzles.get(nxt or "", 0) or None,
                    }
                )
                if nxt and nxt not in seen:
                    queue.append((nxt, depth + 1))
    return sorted(chain, key=lambda e: (e["block"] or 0, e["depth"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=SENDER)
    ap.add_argument("--depth", type=int, default=8)
    args = ap.parse_args()

    relay = follow_relay(args.start, max_depth=args.depth)
    stats = get_json(f"{BASE}/address/{args.start}")
    payload = {
        "sender": args.start,
        "chain_stats": stats.get("chain_stats"),
        "relay_chain": relay,
        "endpoints": sorted({e["to"] for e in relay if e["to"]}),
        "puzzle_touches": [e for e in relay if e.get("puzzle")],
        "aranyn_x": "0x96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
        "interpretation": (
            "[X] = x-coordinate of on-chain P2PK (Block 1 coinbase). "
            "Trace: solve w where w*G = R, then d = (s*w-z)*r^-1 mod n."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2))
    print(f"Relay hops: {len(relay)}")
    print(f"Puzzle touches: {len(payload['puzzle_touches'])}")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
