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

ARANYN_HEX = {
    "r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "trailing_71": "51bba21a2db1a8eb95",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
}
WATCH_ADDRS = {
    "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX": "block1_donation",
    "1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y": "block1_compressed",
    "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E": "signer",
}


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "trace-sender/2"})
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


def follow_relay(
    start: str,
    max_depth: int = 20,
    max_block: int | None = None,
) -> list[dict]:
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
            if max_block is not None and bh and bh > max_block:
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


def scan_cluster_addresses(
    addresses: set[str],
    puzzles: dict[str, int],
    relay_txids: set[str],
    relay_block_min: int,
    relay_block_max: int,
) -> dict:
    """Scan relay-cluster txs in the relay block window for cross-touches."""
    puzzle_hits: list[dict] = []
    watch_hits: list[dict] = []
    op_returns: list[dict] = []
    hex_hits: list[dict] = []
    addr_stats: dict[str, dict] = {}

    for addr in sorted(addresses):
        try:
            stats = get_json(f"{BASE}/address/{addr}")
        except Exception as exc:  # noqa: BLE001
            addr_stats[addr] = {"error": str(exc)}
            continue
        addr_stats[addr] = stats.get("chain_stats", {})
        for tx in get_json(f"{BASE}/address/{addr}/txs"):
            txid = tx["txid"]
            full = get_json(f"{BASE}/tx/{txid}")
            bh = full.get("status", {}).get("block_height") or 0
            in_relay_window = relay_block_min <= bh <= relay_block_max
            if not in_relay_window and txid not in relay_txids:
                continue
            tx_hex_blob = json.dumps(full).lower()
            for label, needle in ARANYN_HEX.items():
                if needle in tx_hex_blob:
                    hex_hits.append(
                        {
                            "address": addr,
                            "txid": txid,
                            "block": bh,
                            "needle": label,
                            "value": needle,
                        }
                    )
            for vo in full["vout"]:
                out_addr = vo.get("scriptpubkey_address")
                payload = decode_op_return(vo.get("scriptpubkey", ""))
                if payload:
                    op_returns.append(
                        {
                            "address": addr,
                            "txid": txid,
                            "block": bh,
                            "text": payload.decode("utf-8", errors="replace"),
                            "hex": payload.hex(),
                        }
                    )
                if not out_addr or out_addr == addr:
                    continue
                if out_addr in puzzles:
                    puzzle_hits.append(
                        {
                            "cluster_addr": addr,
                            "puzzle_addr": out_addr,
                            "puzzle_bits": puzzles[out_addr],
                            "txid": txid,
                            "block": bh,
                            "value_sats": vo.get("value"),
                        }
                    )
                if out_addr in WATCH_ADDRS:
                    watch_hits.append(
                        {
                            "cluster_addr": addr,
                            "watch_addr": out_addr,
                            "watch_label": WATCH_ADDRS[out_addr],
                            "txid": txid,
                            "block": bh,
                        }
                    )
            for vi in full.get("vin", []):
                prevout = vi.get("prevout") or {}
                prev_addr = prevout.get("scriptpubkey_address")
                if not prev_addr or prev_addr == addr:
                    continue
                if prev_addr in puzzles:
                    puzzle_hits.append(
                        {
                            "cluster_addr": addr,
                            "puzzle_addr": prev_addr,
                            "puzzle_bits": puzzles[prev_addr],
                            "txid": txid,
                            "block": bh,
                            "direction": "input",
                        }
                    )
                if prev_addr in WATCH_ADDRS:
                    watch_hits.append(
                        {
                            "cluster_addr": addr,
                            "watch_addr": prev_addr,
                            "watch_label": WATCH_ADDRS[prev_addr],
                            "txid": txid,
                            "block": bh,
                            "direction": "input",
                        }
                    )

    def dedupe(rows: list[dict]) -> list[dict]:
        seen_keys: set[tuple] = set()
        out: list[dict] = []
        for row in rows:
            key = tuple(sorted(row.items()))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            out.append(row)
        return out

    return {
        "relay_block_window": [relay_block_min, relay_block_max],
        "address_stats": addr_stats,
        "puzzle_hits": dedupe(puzzle_hits),
        "watch_hits": dedupe(watch_hits),
        "op_returns": dedupe(op_returns),
        "hex_hits": dedupe(hex_hits),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=SENDER)
    ap.add_argument("--depth", type=int, default=20)
    ap.add_argument(
        "--max-block",
        type=int,
        default=None,
        help="Optional upper block height (default: no limit)",
    )
    ap.add_argument(
        "--scan-focus",
        default="1B35gnsHiC2rJ1SY48jdGE6pQN61Tjphkx",
        help="Extra address to include in cluster scan",
    )
    args = ap.parse_args()

    puzzles = load_puzzle_addrs()
    relay = follow_relay(args.start, max_depth=args.depth, max_block=args.max_block)
    stats = get_json(f"{BASE}/address/{args.start}")

    cluster_addrs: set[str] = {args.start, args.scan_focus}
    cluster_addrs.update(e["from"] for e in relay)
    cluster_addrs.update(e["to"] for e in relay if e["to"])
    relay_txids = {e["txid"] for e in relay}
    relay_blocks = [e["block"] for e in relay if e["block"]]
    relay_block_min = min(relay_blocks) if relay_blocks else 0
    relay_block_max = max(relay_blocks) if relay_blocks else 0
    scan = scan_cluster_addresses(
        cluster_addrs,
        puzzles,
        relay_txids,
        relay_block_min,
        relay_block_max,
    )

    max_block_seen = max((e["block"] or 0) for e in relay) if relay else 0
    payload = {
        "sender": args.start,
        "chain_stats": stats.get("chain_stats"),
        "relay_chain": relay,
        "relay_hops": len(relay),
        "max_block_seen": max_block_seen,
        "endpoints": sorted({e["to"] for e in relay if e["to"]}),
        "cluster_addresses": sorted(cluster_addrs),
        "puzzle_touches": [e for e in relay if e.get("puzzle")],
        "cluster_scan": scan,
        "aranyn_x": "0x96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
        "interpretation": (
            "[X] = x-coordinate of on-chain P2PK (Block 1 coinbase). "
            "Trace: solve w where w*G = R, then d = (s*w-z)*r^-1 mod n."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2))
    print(f"Relay hops: {len(relay)}")
    print(f"Max block: {max_block_seen}")
    print(f"Cluster addresses: {len(cluster_addrs)}")
    print(f"Relay puzzle touches: {len(payload['puzzle_touches'])}")
    print(f"Cluster puzzle hits: {len(scan['puzzle_hits'])}")
    print(f"Watch hits: {len(scan['watch_hits'])}")
    print(f"OP_RETURN messages: {len(scan['op_returns'])}")
    print(f"Hex hits: {len(scan['hex_hits'])}")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
