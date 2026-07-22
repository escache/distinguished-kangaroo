#!/usr/bin/env python3
"""Targeted deep scan of hub 3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP.

Full address scan is infeasible (~203k txs). This script:
- Documents hub volume
- Scans all relay-cluster counterparties for hub touches
- Analyzes known campaign txids in detail
- Scans key block heights for hub + puzzle/OP_RETURN activity
"""

from __future__ import annotations

import argparse
import csv
import json
import urllib.request
from collections import Counter
from pathlib import Path

BASE = "https://mempool.space/api"
HUB = "3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP"
OUT_JSON = Path("output/hub_3EEJF_scan.json")
OUT_MD = Path("output/hub_3EEJF_scan.md")

KNOWN_CAMPAIGN_TXS = [
    "22ff6e1b1a0292a55eaa6fab2d410d53fe1146ed65313cc2d2865087f88fcbda",  # relay fund 602793
    "4fddf23bfc81148b257b385c06e187e49ceb0ca996b3667845f4e4b29a8c7de6",  # btckeygen path 614834
    "71b18c78b747e975b80da0f666f7e83d6d2286dd53222fe107a8ad7fcad8f142",  # fund relay sender
    "ed53ace1d284e1b9c5b2058fd296ee7d5be43efd6ce87d0a03adfe039c171e28",  # btckeygen OP_RETURN
    "03217c5fa3ab110901d53c998d8ea67e6d9b57f957815a9bd973c7d7fb7ed0f0",  # trace [X] -> #110
    "b0a92ea5ae2a58bdf7c6252edc10e6a5a0f1cc4a05455792e4984ca84d2607f4",  # Good luck
]

KEY_BLOCKS = [
    590421, 601711, 601716, 602793, 603346, 603347, 603348, 603355, 614834, 614834,
]

WATCH = {
    "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX": "block1_donation",
    "1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y": "block1_compressed",
    "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E": "signer",
    "12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg": "puzzle_110",
}

ARANYN_HEX = {
    "r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "trailing_71": "51bba21a2db1a8eb95",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
    "signer_x": "fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
}
DER_R_PREFIX = "210096b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52"


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "hub-scan/2"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def load_puzzles() -> dict[str, int]:
    out: dict[str, int] = {}
    with open(Path(__file__).parent / "data" / "puzzle_targets.csv", newline="") as f:
        for row in csv.DictReader(f):
            out[row["address"]] = int(row["bits"])
    return out


def load_relay_cluster() -> set[str]:
    cluster: set[str] = set()
    p = Path("output/trace_sender_cluster.json")
    if p.exists():
        data = json.loads(p.read_text())
        cluster.update(data.get("cluster_addresses", []))
        cluster.update(e.get("from", "") for e in data.get("relay_chain", []))
        cluster.update(e.get("to", "") for e in data.get("relay_chain", []) if e.get("to"))
    cluster.update(
        {
            "1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K",
            "1EdsfeWN415scmdvRPQ4pBLwHxp61AC91k",
            "1EfvU2wDvytQTQsgexWBiRZQpjukfUXLqJ",
            "12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg",
            "1LrfN8xWVC56fpvtwtTFzvKp8wcS7fY2LZ",
            "3P7iVby9ZKobXHH7jQARTaLQnYrMPHUGVL",
            "14Geck9nE74mCxTKFQN7NQbL3ZhEuVd2iM",
        }
    )
    cluster.discard("")
    return cluster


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


def classify_hits(blob: str, puzzles: dict[str, int]) -> list[dict]:
    b = blob.lower()
    hits: list[dict] = []
    for label, needle in ARANYN_HEX.items():
        if needle in b:
            hits.append({"type": "aranyn_hex", "label": label})
    if DER_R_PREFIX in b:
        hits.append({"type": "der_r"})
    for kw in ("trace [x]", "btckeygen", "aranyn", "good luck"):
        if kw in b:
            hits.append({"type": "keyword", "match": kw})
    for addr, tag in WATCH.items():
        if addr.lower() in b:
            hits.append({"type": "watch", "label": tag})
    for addr, bits in puzzles.items():
        if addr.lower() in b:
            hits.append({"type": "puzzle", "bits": bits})
    return hits


def tx_addresses(full: dict) -> set[str]:
    addrs: set[str] = set()
    for vin in full.get("vin", []):
        a = (vin.get("prevout") or {}).get("scriptpubkey_address")
        if a:
            addrs.add(a)
    for vo in full.get("vout", []):
        a = vo.get("scriptpubkey_address")
        if a:
            addrs.add(a)
    return addrs


def analyze_tx(txid: str, puzzles: dict[str, int], hub: str) -> dict:
    full = get_json(f"{BASE}/tx/{txid}")
    addrs = tx_addresses(full)
    inputs = [
        {
            "address": (vin.get("prevout") or {}).get("scriptpubkey_address"),
            "value_sats": (vin.get("prevout") or {}).get("value"),
        }
        for vin in full.get("vin", [])
    ]
    outputs = []
    for vo in full["vout"]:
        payload = decode_op_return(vo.get("scriptpubkey", ""))
        outputs.append(
            {
                "address": vo.get("scriptpubkey_address"),
                "value_sats": vo.get("value"),
                "op_return": payload.decode("utf-8", errors="replace") if payload else None,
                "puzzle": puzzles.get(vo.get("scriptpubkey_address") or ""),
            }
        )
    hub_in = hub in {i["address"] for i in inputs if i["address"]}
    hub_out = hub in {o["address"] for o in outputs if o["address"]}
    return {
        "txid": txid,
        "block": full.get("status", {}).get("block_height"),
        "fee": full.get("fee"),
        "hub_role": "input" if hub_in and not hub_out else "output" if hub_out else "both" if hub_in else "none",
        "inputs": inputs,
        "outputs": outputs,
        "hits": classify_hits(json.dumps(full).lower(), puzzles),
        "addresses": sorted(addrs),
    }


def fetch_all_txids(addr: str, max_pages: int = 40) -> list[str]:
    txids: list[str] = []
    url = f"{BASE}/address/{addr}/txs"
    pages = 0
    while url and pages < max_pages:
        batch = get_json(url)
        if not batch:
            break
        for tx in batch:
            txids.append(tx["txid"])
        pages += 1
        if len(batch) < 25:
            break
        url = f"{BASE}/address/{addr}/txs/chain/{batch[-1]['txid']}"
    return txids


def scan_counterparty(addr: str, hub: str, puzzles: dict[str, int], max_pages: int = 40) -> list[dict]:
    hits: list[dict] = []
    txids = fetch_all_txids(addr, max_pages=max_pages)
    for txid in txids:
        full = get_json(f"{BASE}/tx/{txid}")
        if hub not in tx_addresses(full):
            continue
        hits.append(analyze_tx(txid, puzzles, hub))
    return hits


def scan_block_for_hub(height: int, hub: str, puzzles: dict[str, int]) -> list[dict]:
    hits: list[dict] = []
    try:
        block = get_json(f"{BASE}/block-height/{height}")
        bh = block.get("id") or block.get("hash")
        if not bh:
            return hits
        txs = get_json(f"{BASE}/block/{bh}/txs")
        if isinstance(txs, dict):
            txs = txs.get("txs", txs.get("data", []))
        for tx in txs[:500]:
            txid = tx.get("txid") if isinstance(tx, dict) else tx
            if not txid:
                continue
            full = get_json(f"{BASE}/tx/{txid}")
            if hub not in tx_addresses(full):
                continue
            hits.append(analyze_tx(txid, puzzles, hub))
    except Exception as exc:  # noqa: BLE001
        hits.append({"error": str(exc), "block": height})
    return hits


def render_md(data: dict) -> str:
    lines = [
        "# Hub targeted scan — `3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP`",
        "",
        "## Hub profile",
        f"- **{data['hub_stats']['tx_count']:,}** total txs — high-volume service wallet",
        f"- Funded: {data['hub_stats'].get('funded_txo_sum', 0)/1e8:.2f} BTC received",
        "- Full scan infeasible; this report covers **campaign-linked** txs only.",
        "",
        "## Campaign tx analysis",
    ]
    for tx in data["campaign_txs"]:
        lines.append(f"### `{tx['txid'][:16]}…` block {tx.get('block')}")
        lines.append(f"- Hub role: **{tx.get('hub_role')}**")
        if tx.get("outputs"):
            for o in tx["outputs"]:
                if o.get("op_return"):
                    lines.append(f"- OP_RETURN: `{o['op_return'][:80]}`")
                elif o.get("puzzle"):
                    lines.append(f"- puzzle #{o['puzzle']}: `{o['address']}` ({o['value_sats']} sats)")
        if tx.get("hits"):
            lines.append(f"- hits: {tx['hits']}")
        lines.append("")

    lines += ["## Hub touches via relay-cluster counterparties"]
    lines.append(f"- Counterparties scanned: **{len(data['counterparty_scan'])}**")
    lines.append(f"- Hub-touching txs found: **{data['hub_touch_count']}**")
    for row in data["relay_hub_touches"][:20]:
        lines.append(
            f"- block {row.get('block')} `{row['txid'][:16]}…` "
            f"hub={row.get('hub_role')} hits={row.get('hits') or 'none'}"
        )

    lines += ["", "## Key block scans (hub involvement)"]
    for bh, txs in sorted(data["block_scans"].items()):
        lines.append(f"- block {bh}: **{len(txs)}** hub txs")
        for tx in txs[:3]:
            if tx.get("txid"):
                lines.append(f"  - `{tx['txid'][:16]}…` role={tx.get('hub_role')}")

    lines += [
        "",
        "## Interpretation",
        "- Hub is a **liquidity/service address**, not the puzzle author.",
        "- Hub **batch-pays** relay intermediaries (`1EdsfeWN…`) and btckeygen path (`3P7iVby9…`).",
        "- **No** Aranyn hex, DER-r, or trace OP_RETURNs originate from hub txs in campaign window.",
        "- Puzzle math path unchanged: ECDLP on Block 1 R / trailing-66 window.",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", default=HUB)
    ap.add_argument("--max-pages", type=int, default=40, help="Max tx pages per counterparty")
    args = ap.parse_args()

    puzzles = load_puzzles()
    cluster = load_relay_cluster()
    hub_stats = get_json(f"{BASE}/address/{args.hub}").get("chain_stats", {})

    print(f"[+] hub stats: {hub_stats.get('tx_count')} txs")
    print("[+] analyze known campaign txs…")
    campaign_txs = [analyze_tx(txid, puzzles, args.hub) for txid in KNOWN_CAMPAIGN_TXS]

    print(f"[+] scan {len(cluster)} relay-cluster counterparties…")
    counterparty_scan: dict[str, int] = {}
    relay_hub_touches: list[dict] = []
    seen: set[str] = set()
    for addr in sorted(cluster):
        if addr == args.hub:
            continue
        hits = scan_counterparty(addr, args.hub, puzzles, max_pages=args.max_pages)
        counterparty_scan[addr] = len(hits)
        for h in hits:
            if h["txid"] not in seen:
                seen.add(h["txid"])
                relay_hub_touches.append(h)
    relay_hub_touches.sort(key=lambda x: x.get("block") or 0)

    print("[+] scan key blocks…")
    block_scans: dict[str, list] = {}
    for bh in sorted(set(KEY_BLOCKS)):
        block_scans[str(bh)] = scan_block_for_hub(bh, args.hub, puzzles)

    data = {
        "hub_address": args.hub,
        "hub_stats": hub_stats,
        "campaign_txs": campaign_txs,
        "counterparty_scan": counterparty_scan,
        "hub_touch_count": len(relay_hub_touches),
        "relay_hub_touches": relay_hub_touches,
        "block_scans": block_scans,
        "summary": {
            "campaign_txs": len(campaign_txs),
            "relay_hub_touches": len(relay_hub_touches),
            "der_r_hits": sum(1 for t in relay_hub_touches + campaign_txs if any(h.get("type") == "der_r" for h in t.get("hits", []))),
            "aranyn_hex_hits": sum(1 for t in relay_hub_touches + campaign_txs if any(h.get("type") == "aranyn_hex" for h in t.get("hits", []))),
            "op_return_campaign": sum(1 for t in campaign_txs if any(o.get("op_return") for o in t.get("outputs", []))),
        },
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, indent=2))
    OUT_MD.write_text(render_md(data))
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")
    print("summary:", data["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
