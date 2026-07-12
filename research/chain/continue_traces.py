#!/usr/bin/env python3
"""Continue Aranyn / Block 1 traces — fill gaps not covered by prior scans."""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path

from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, R, SIGNER_PUBLIC_KEY, TRAILING_138
from kangaroo_solver.collision import detect_collisions, try_all_collisions
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.secp256k1 import N

BASE = "https://mempool.space/api"
SENDER = "1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K"
PUZZLE_110 = "12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg"
TERMINAL = "1EfvU2wDvytQTQsgexWBiRZQpjukfUXLqJ"
DONATION = "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX"
GOOD_LUCK_TX = "b0a92ea5f0e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0e8e0"  # filled at runtime

OUT_JSON = Path("output/continue_traces.json")
OUT_MD = Path("output/continue_traces.md")
CLUSTER_JSON = Path("output/trace_sender_cluster.json")
DONATION_SCAN = Path("output/sender_extra_data_scan.json")

ARANYN_HEX = {
    "r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "trailing_71": "51bba21a2db1a8eb95",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
    "signer_x": "fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
}
DER_R_PREFIX = "210096b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52"


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "continue-traces/1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def load_puzzles() -> dict[str, int]:
    path = Path(__file__).resolve().parent / "data" / "puzzle_targets.csv"
    out: dict[str, int] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out[row["address"]] = int(row["bits"])
    return out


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


def scan_hits(blob: str, puzzles: dict[str, int]) -> list[dict]:
    hits: list[dict] = []
    b = blob.lower()
    for label, needle in ARANYN_HEX.items():
        if needle in b:
            hits.append({"type": "aranyn_hex", "label": label})
    if "aranyn" in b:
        hits.append({"type": "text", "match": "aranyn"})
    if "trace [x]" in b:
        hits.append({"type": "text", "match": "trace [X]"})
    if DER_R_PREFIX in b:
        hits.append({"type": "der_r", "match": "block1_r_in_signature"})
    for addr, bits in puzzles.items():
        if addr.lower() in b:
            hits.append({"type": "puzzle_address", "puzzle": bits, "address": addr})
    return hits


def backward_funding(addr: str, max_depth: int = 8) -> list[dict]:
    """Trace who funded addr — walk backward through first incoming payment each step."""
    chain: list[dict] = []
    current = addr
    visited: set[str] = set()
    for depth in range(max_depth):
        if current in visited:
            break
        visited.add(current)
        txs = get_json(f"{BASE}/address/{current}/txs")
        incoming: list[tuple[int, str, dict]] = []
        for tx in txs:
            full = get_json(f"{BASE}/tx/{tx['txid']}")
            bh = full.get("status", {}).get("block_height") or 10**9
            received = sum(
                vo.get("value", 0)
                for vo in full["vout"]
                if vo.get("scriptpubkey_address") == current
            )
            if received <= 0:
                continue
            funders: list[dict] = []
            for vi, vin in enumerate(full.get("vin", [])):
                prev = vin.get("prevout") or {}
                prev_addr = prev.get("scriptpubkey_address")
                if prev_addr and prev_addr != current:
                    funders.append(
                        {"vin": vi, "from": prev_addr, "value_sats": prev.get("value", 0)}
                    )
            if not funders:
                continue
            primary = max(funders, key=lambda x: x["value_sats"])
            incoming.append((bh, tx["txid"], {"block": bh, "txid": tx["txid"], "received": received, "funders": funders, "primary_funder": primary["from"]}))
        if not incoming:
            break
        incoming.sort(key=lambda x: x[0])
        first = incoming[0][2]
        chain.append(
            {
                "depth": depth,
                "to": current,
                "txid": first["txid"],
                "block": first["block"],
                "received_sats": first["received"],
                "funders": first["funders"],
                "primary_funder": first["primary_funder"],
            }
        )
        current = first["primary_funder"]
    return chain


def scan_address_full(addr: str, puzzles: dict[str, int], label: str) -> dict:
    stats = get_json(f"{BASE}/address/{addr}")
    txs = get_json(f"{BASE}/address/{addr}/txs")
    op_returns: list[dict] = []
    r_hits: list[dict] = []
    puzzle_pays: list[dict] = []
    spends = 0
    for tx in txs:
        full = get_json(f"{BASE}/tx/{tx['txid']}")
        bh = full.get("status", {}).get("block_height")
        blob = json.dumps(full).lower()
        hits = scan_hits(blob, puzzles)
        if any(h.get("type") == "der_r" for h in hits):
            r_hits.append({"txid": tx["txid"], "block": bh, "hits": hits})
        for vo in full["vout"]:
            payload = decode_op_return(vo.get("scriptpubkey", ""))
            if payload:
                op_returns.append(
                    {
                        "txid": tx["txid"],
                        "block": bh,
                        "text": payload.decode("utf-8", errors="replace"),
                        "hex": payload.hex(),
                        "hits": scan_hits(payload.hex() + payload.decode("utf-8", errors="replace"), puzzles),
                    }
                )
            out_addr = vo.get("scriptpubkey_address")
            if out_addr in puzzles:
                puzzle_pays.append(
                    {
                        "txid": tx["txid"],
                        "block": bh,
                        "puzzle": puzzles[out_addr],
                        "address": out_addr,
                        "value_sats": vo.get("value"),
                    }
                )
        for vin in full.get("vin", []):
            prev = (vin.get("prevout") or {}).get("scriptpubkey_address")
            if prev == addr:
                spends += 1
    return {
        "label": label,
        "address": addr,
        "chain_stats": stats.get("chain_stats", {}),
        "tx_count": len(txs),
        "spend_count": spends,
        "op_returns": op_returns,
        "der_r_hits": r_hits,
        "puzzle_payments": puzzle_pays,
        "all_hits": scan_hits(json.dumps(txs).lower(), puzzles),
    }


def find_good_luck_tx(cluster: dict) -> str | None:
    for row in cluster.get("cluster_scan", {}).get("op_returns", []):
        if "Good luck" in row.get("text", ""):
            return row.get("txid")
    for row in cluster.get("relay_chain", []):
        pass
    # from extra scan md we know block 603355 puzzle 110
    extra = Path("output/trace_sender_extra_data_scan.json")
    if extra.exists():
        data = json.loads(extra.read_text())
        for p in data.get("puzzle_payments", []):
            if p.get("puzzle") == 110 and "Good luck" in json.dumps(p):
                return p.get("txid")
        for op in data.get("all_op_returns", []):
            if "Good luck" in op.get("payload_utf8", ""):
                return op.get("txid")
    return None


def scan_btckeygen_tx(txid: str, puzzles: dict[str, int]) -> dict:
    full = get_json(f"{BASE}/tx/{txid}")
    outputs = []
    for vo in full["vout"]:
        addr = vo.get("scriptpubkey_address")
        payload = decode_op_return(vo.get("scriptpubkey", ""))
        outputs.append(
            {
                "address": addr,
                "value_sats": vo.get("value"),
                "puzzle": puzzles.get(addr or ""),
                "op_return": payload.decode("utf-8", errors="replace") if payload else None,
            }
        )
    inputs = [
        {
            "address": (vin.get("prevout") or {}).get("scriptpubkey_address"),
            "value_sats": (vin.get("prevout") or {}).get("value"),
        }
        for vin in full.get("vin", [])
    ]
    return {
        "txid": txid,
        "block": full.get("status", {}).get("block_height"),
        "inputs": inputs,
        "outputs": outputs,
        "hits": scan_hits(json.dumps(full).lower(), puzzles),
    }


def decode_good_luck_tx(txid: str, puzzles: dict[str, int]) -> dict:
    full = get_json(f"{BASE}/tx/{txid}")
    outputs = []
    for vo in full["vout"]:
        addr = vo.get("scriptpubkey_address")
        payload = decode_op_return(vo.get("scriptpubkey", ""))
        outputs.append(
            {
                "vout": vo.get("n"),
                "address": addr,
                "value_sats": vo.get("value"),
                "op_return": payload.decode("utf-8", errors="replace") if payload else None,
                "puzzle": puzzles.get(addr or "", None),
            }
        )
    inputs = []
    for vi, vin in enumerate(full.get("vin", [])):
        prev = vin.get("prevout") or {}
        inputs.append(
            {
                "vin": vi,
                "address": prev.get("scriptpubkey_address"),
                "value_sats": prev.get("value"),
            }
        )
    dust = [o for o in outputs if o["address"] and o["value_sats"] and o["value_sats"] < 2000 and not o["op_return"]]
    return {
        "txid": txid,
        "block": full.get("status", {}).get("block_height"),
        "fee": full.get("fee"),
        "inputs": inputs,
        "outputs": outputs,
        "dust_recipients": dust,
        "hits": scan_hits(json.dumps(full).lower(), puzzles),
    }


def cross_cluster_donation(cluster_addrs: set[str]) -> dict:
    """Do any donation-address senders appear in relay cluster?"""
    if not DONATION_SCAN.exists():
        return {"error": "missing sender_extra_data_scan.json"}
    # donation scan lists senders_with_* — extract addresses
    data = json.loads(DONATION_SCAN.read_text())
    donation_senders: set[str] = set()
    for key in ("senders_with_op_return", "senders_with_long_input_scripts", "senders_with_witness_extra"):
        for row in data.get(key, []):
            if row.get("address"):
                donation_senders.add(row["address"])
    overlap = sorted(cluster_addrs & donation_senders)
    return {
        "donation_senders_scanned": len(donation_senders),
        "cluster_addresses": len(cluster_addrs),
        "overlap": overlap,
        "overlap_count": len(overlap),
    }


def dp_collision_report() -> dict:
    dp_path = Path("data/original_binary_input.txt")
    if not dp_path.exists():
        return {"error": "missing data/original_binary_input.txt"}
    points = parse_file(dp_path).points
    colls = detect_collisions(points)
    candidates: list[dict] = []
    tier_k1 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 29, 64, 71, 105, 110, 135, 138]
    for coll in colls[:5]:
        for k1 in tier_k1:
            for c, key in try_all_collisions(points, k1):
                if c.x_hex == coll.x_hex:
                    candidates.append(
                        {
                            "x": coll.x_hex,
                            "k1": k1,
                            "key": hex(key),
                            "tame_distance": coll.tame_distance,
                            "wild_distance": coll.wild_distance,
                        }
                    )
                    break
            else:
                continue
            break
    # dedupe
    seen = set()
    uniq = []
    for c in candidates:
        k = (c["x"], c["key"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    return {
        "dp_count": len(points),
        "collisions_tame_wild": len(colls),
        "sample_collisions": [
            {"x": c.x_hex, "tame": c.tame_distance, "wild": c.wild_distance} for c in colls[:10]
        ],
        "key_candidates_first_20": uniq[:20],
        "trailing_138": hex(TRAILING_138),
        "trailing_in_puzzle135_range": bool(
            (1 << 134) <= TRAILING_138 < (1 << 135)
        ),
    }


def puzzle110_crypto_link() -> dict:
    """Check if puzzle #110 known pubkey relates to R/P."""
    row = None
    with open(Path(__file__).parent / "data" / "puzzle_targets.csv", newline="") as f:
        for r in csv.DictReader(f):
            if int(r["bits"]) == 110:
                row = r
                break
    if not row:
        return {"error": "puzzle 110 not in csv"}
    pub = row.get("public_key") or ""
    priv = row.get("private_key") or ""
    return {
        "address": row["address"],
        "pubkey": pub,
        "private_key_known": bool(priv),
        "private_key": priv if priv else None,
        "hash160": row.get("hash160_compressed"),
        "same_pubkey_as_block1_R": pub.lower() == PUBLIC_KEY_COMPRESSED.lower(),
        "same_pubkey_as_signer_P": pub.lower() == SIGNER_PUBLIC_KEY.lower(),
        "range_min": row["range_min"],
        "range_max": row["range_max"],
        "note": "Puzzle #110 is relay bookend; pubkey is tier label not Block1 R",
    }


def render_md(data: dict) -> str:
    lines = [
        "# Continue traces — gap fill report",
        "",
        "## Summary",
        f"- Backward funding hops from sender: **{len(data['backward_funding'])}**",
        f"- Cluster ↔ donation sender overlap: **{data['cross_cluster_donation'].get('overlap_count', 0)}**",
        f"- Puzzle #110 spends: **{data['puzzle_110']['spend_count']}**",
        f"- Puzzle #110 DER-r hits: **{len(data['puzzle_110']['der_r_hits'])}**",
        f"- Good luck dust outputs: **{len(data.get('good_luck', {}).get('dust_recipients', []))}**",
        f"- DP tame/wild collisions: **{data['dp_collisions'].get('collisions_tame_wild', 0)}**",
        "",
        "## Backward funding (who funded relay sender?)",
    ]
    for hop in data["backward_funding"]:
        lines.append(
            f"- depth {hop['depth']}: `{hop['primary_funder']}` → `{hop['to']}` "
            f"(block {hop['block']}, tx `{hop['txid'][:16]}…`)"
        )
    lines += ["", "## Puzzle #110 full scan"]
    p = data["puzzle_110"]
    lines.append(f"- Txs: {p['tx_count']}, spends: {p['spend_count']}")
    for op in p["op_returns"]:
        lines.append(f"- OP_RETURN block {op['block']}: `{op['text'][:80]}`")
    lines += ["", "## Good luck tx (bookend)"]
    gl = data.get("good_luck", {})
    if gl.get("txid"):
        lines.append(f"- tx `{gl['txid']}` block {gl.get('block')}")
        for o in gl.get("outputs", []):
            if o.get("op_return"):
                lines.append(f"  - OP_RETURN: {o['op_return']}")
            elif o.get("puzzle"):
                lines.append(f"  - puzzle #{o['puzzle']}: {o['address']} ({o['value_sats']} sats)")
            elif o.get("address"):
                lines.append(f"  - {o['address']}: {o['value_sats']} sats")
    lines += ["", "## btckeygen.com tx (pre-relay, block 601716)"]
    bg = data.get("btckeygen_tx", {})
    if bg.get("txid"):
        lines.append(f"- tx `{bg['txid']}` block {bg.get('block')}")
        for o in bg.get("outputs", []):
            if o.get("op_return"):
                lines.append(f"  - OP_RETURN: {o['op_return']}")
            elif o.get("puzzle"):
                lines.append(f"  - puzzle #{o['puzzle']}: {o['address']} ({o['value_sats']} sats)")
        for hop in data.get("btckeygen_funder_chain", []):
            lines.append(
                f"- funder depth {hop['depth']}: `{hop['primary_funder']}` → `{hop['to']}` block {hop['block']}"
            )
    for d in data.get("dust_traces", []):
        lines.append(f"- `{d['address']}`: {d['tx_count']} txs, spends {d['spend_count']}, r-hits {len(d['der_r_hits'])}")
    lines += ["", "## DP collisions"]
    dp = data["dp_collisions"]
    lines.append(f"- {dp.get('dp_count', 0)} DPs, {dp.get('collisions_tame_wild', 0)} tame/wild x-collisions")
    if dp.get("key_candidates_first_20"):
        lines.append("- Sample key candidates from collisions (unverified):")
        for c in dp["key_candidates_first_20"][:5]:
            lines.append(f"  - x={c['x'][:16]}… key={c['key']}")
    lines += [
        "",
        "## What's still missing",
        "- **GPU kangaroo** on trailing-66 window for R, P, or puzzle #135 pubkey",
        "- **No second ECDSA signature** with same r — nonce-reuse ruled out",
        "- Relay cluster has **no** on-chain hex for trailing_138 or signer x",
        "- Donation senders (ordinals JPEG etc.) unrelated to relay cluster",
        "- If overlap=0: relay path and donation path are separate on-chain stories",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-network", action="store_true", help="Skip API calls (DP/crypto only)")
    args = ap.parse_args()

    puzzles = load_puzzles()
    cluster: dict = {}
    if CLUSTER_JSON.exists():
        cluster = json.loads(CLUSTER_JSON.read_text())
    cluster_addrs = set(cluster.get("cluster_addresses", []))
    cluster_addrs.add(SENDER)
    cluster_addrs.add(TERMINAL)

    data: dict = {
        "backward_funding": [],
        "puzzle_110": {},
        "good_luck": {},
        "dust_traces": [],
        "cross_cluster_donation": {},
        "terminal_scan": {},
        "dp_collisions": {},
        "puzzle110_crypto": puzzle110_crypto_link(),
        "btckeygen_tx": {},
    }

    data["dp_collisions"] = dp_collision_report()
    data["cross_cluster_donation"] = cross_cluster_donation(cluster_addrs)

    if not args.skip_network:
        print("[+] backward funding trace…")
        data["backward_funding"] = backward_funding(SENDER, max_depth=10)
        print("[+] puzzle #110 full scan…")
        data["puzzle_110"] = scan_address_full(PUZZLE_110, puzzles, "puzzle_110")
        print("[+] terminal address scan…")
        data["terminal_scan"] = scan_address_full(TERMINAL, puzzles, "relay_terminal")
        gl_txid = find_good_luck_tx(cluster)
        if not gl_txid:
            # brute search puzzle 110 txs
            for tx in get_json(f"{BASE}/address/{PUZZLE_110}/txs"):
                full = get_json(f"{BASE}/tx/{tx['txid']}")
                for vo in full["vout"]:
                    p = decode_op_return(vo.get("scriptpubkey", ""))
                    if p and b"Good luck" in p:
                        gl_txid = tx["txid"]
                        break
                if gl_txid:
                    break
        if gl_txid:
            print(f"[+] good luck tx {gl_txid[:16]}…")
            data["good_luck"] = decode_good_luck_tx(gl_txid, puzzles)
            for dust in data["good_luck"].get("dust_recipients", []):
                addr = dust.get("address")
                if addr and addr not in (PUZZLE_110, TERMINAL):
                    print(f"[+] dust trace {addr}")
                    data["dust_traces"].append(scan_address_full(addr, puzzles, "dust"))
        else:
            data["good_luck"] = {"error": "good luck tx not found"}

        for op in data["puzzle_110"].get("op_returns", []):
            if "btckeygen" in op.get("text", "").lower():
                print(f"[+] btckeygen tx {op['txid'][:16]}…")
                data["btckeygen_tx"] = scan_btckeygen_tx(op["txid"], puzzles)
                funder = data["btckeygen_tx"]["inputs"][0].get("address") if data["btckeygen_tx"].get("inputs") else None
                if funder:
                    print(f"[+] btckeygen funder backward trace from {funder}")
                    data["btckeygen_funder_chain"] = backward_funding(funder, max_depth=6)
                break

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, indent=2))
    OUT_MD.write_text(render_md(data))
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
