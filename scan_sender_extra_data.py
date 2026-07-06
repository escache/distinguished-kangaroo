#!/usr/bin/env python3
"""Scan sender / relay-cluster txs for OP_RETURN, extra scripts, witness data, Aranyn hits."""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path

BASE = "https://mempool.space/api"
DEFAULT_SENDER = "1A9pDbsousBMqAENF2jGL3rQZHJsPMuP1K"
CLUSTER_JSON = Path("output/trace_sender_cluster.json")
OUT_JSON = Path("output/trace_sender_extra_data_scan.json")
OUT_MD = Path("output/trace_sender_extra_data_scan.md")

ARANYN_HEX = {
    "r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "trailing_71": "51bba21a2db1a8eb95",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
    "signer_pubkey_x": "fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
}
WATCH_ADDRS = {
    "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX": "block1_donation",
    "1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y": "block1_compressed",
    "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E": "signer",
    "12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg": "puzzle_110",
}


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "sender-extra-scan/1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def load_puzzle_addrs() -> dict[str, int]:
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
            hits.append({"type": "aranyn_hex", "label": label, "needle": needle})
    for addr, tag in WATCH_ADDRS.items():
        if addr.lower() in b:
            hits.append({"type": "watch_address", "label": tag, "address": addr})
    for addr, bits in puzzles.items():
        if addr.lower() in b:
            hits.append({"type": "puzzle_address", "puzzle": bits, "address": addr})
    if "aranyn" in b:
        hits.append({"type": "text", "match": "aranyn"})
    if "trace [x]" in b or "trace [X]" in blob:
        hits.append({"type": "text", "match": "trace [X]"})
    return hits


def collect_address_extra(addr: str, puzzles: dict[str, int], max_txs: int = 25) -> dict:
    stats = get_json(f"{BASE}/address/{addr}")
    txs = get_json(f"{BASE}/address/{addr}/txs")[:max_txs]
    op_returns: list[dict] = []
    extra_outputs: list[dict] = []
    input_extras: list[dict] = []
    witness_extras: list[dict] = []
    funding_sources: list[dict] = []
    puzzle_payments: list[dict] = []

    for tx in txs:
        full = get_json(f"{BASE}/tx/{tx['txid']}")
        bh = full.get("status", {}).get("block_height")
        tx_blob = json.dumps(full).lower()

        for vi, vin in enumerate(full.get("vin", [])):
            prev = vin.get("prevout") or {}
            prev_addr = prev.get("scriptpubkey_address")
            if prev_addr and addr in json.dumps(full.get("vin", [])):
                # funding into this address's spend
                pass
            sp = vin.get("scriptsig", "") or ""
            wit = vin.get("witness") or []
            if len(sp) > 140:
                input_extras.append(
                    {
                        "txid": tx["txid"],
                        "vin": vi,
                        "block": bh,
                        "hex": sp,
                        "hits": scan_hits(sp, puzzles),
                    }
                )
            for wi, w in enumerate(wit):
                if w and len(w) > 66:
                    witness_extras.append(
                        {
                            "txid": tx["txid"],
                            "vin": vi,
                            "witness_index": wi,
                            "hex": w,
                            "hits": scan_hits(w, puzzles),
                        }
                    )

        for vo, vout in enumerate(full["vout"]):
            out_addr = vout.get("scriptpubkey_address")
            sp = vout.get("scriptpubkey", "") or ""
            val = vout.get("value", 0)
            if out_addr in puzzles:
                puzzle_payments.append(
                    {
                        "txid": tx["txid"],
                        "block": bh,
                        "puzzle": puzzles[out_addr],
                        "address": out_addr,
                        "value_sats": val,
                    }
                )
            payload = decode_op_return(sp)
            if payload is not None:
                text = payload.decode("utf-8", errors="replace")
                op_returns.append(
                    {
                        "txid": tx["txid"],
                        "vout": vo,
                        "block": bh,
                        "value_sats": val,
                        "hex": sp,
                        "payload_hex": payload.hex(),
                        "payload_utf8": text,
                        "hits": scan_hits(sp + text, puzzles),
                    }
                )
            elif sp and not sp.startswith("76a914") and not sp.startswith("0014") and not sp.startswith("5120"):
                extra_outputs.append(
                    {
                        "txid": tx["txid"],
                        "vout": vo,
                        "block": bh,
                        "hex": sp[:200],
                        "hits": scan_hits(sp, puzzles),
                    }
                )

        # first-tx funding trace for sender
        if tx == txs[-1]:  # oldest in page
            for vin in full.get("vin", []):
                prev = vin.get("prevout") or {}
                pa = prev.get("scriptpubkey_address")
                if pa:
                    funding_sources.append(
                        {
                            "txid": tx["txid"],
                            "block": bh,
                            "from": pa,
                            "value_sats": prev.get("value"),
                        }
                    )

    return {
        "address": addr,
        "chain_stats": stats.get("chain_stats"),
        "txs_scanned": len(txs),
        "op_returns": op_returns,
        "extra_outputs": extra_outputs,
        "input_extras": input_extras,
        "witness_extras": witness_extras,
        "puzzle_payments": puzzle_payments,
        "funding_sources_oldest_tx": funding_sources,
        "any_hits": any(
            item.get("hits")
            for group in (op_returns, extra_outputs, input_extras, witness_extras)
            for item in group
        ),
    }


def cluster_addresses(sender: str) -> list[str]:
    addrs = {sender}
    if CLUSTER_JSON.exists():
        data = json.loads(CLUSTER_JSON.read_text())
        addrs.update(data.get("cluster_addresses", []))
        addrs.update(data.get("endpoints", []))
    return sorted(addrs)


def render_md(report: dict) -> str:
    lines = [
        "# Trace sender extra data scan",
        "",
        f"Primary sender: `{report['primary_sender']}`",
        f"Addresses scanned: **{len(report['addresses'])}**",
        "",
        "## OP_RETURN messages (all cluster)",
        "",
    ]
    for op in report["all_op_returns"]:
        lines.append(
            f"- **block {op['block']}** `{op['address']}`: \"{op['payload_utf8']}\" "
            f"({op['value_sats']} sats → {op.get('payee','')})"
        )
    lines.extend(["", "## Puzzle payments", ""])
    if report["all_puzzle_payments"]:
        for p in report["all_puzzle_payments"]:
            lines.append(f"- #{p['puzzle']} `{p['address']}` block {p['block']} ({p['value_sats']} sats)")
    else:
        lines.append("- (see per-address)")
    lines.extend(["", "## Aranyn / watch hits", ""])
    if report["aranyn_or_watch_hits"]:
        for h in report["aranyn_or_watch_hits"]:
            lines.append(f"- {h}")
    else:
        lines.append("- **None** in trace cluster txs")
    lines.extend(["", "## Funding (sender oldest tx)", ""])
    for f in report.get("sender_funding", []):
        lines.append(f"- `{f['from']}` → sender ({f['value_sats']} sats) block {f['block']}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sender", default=DEFAULT_SENDER)
    ap.add_argument("--max-txs", type=int, default=25)
    args = ap.parse_args()

    puzzles = load_puzzle_addrs()
    addresses = cluster_addresses(args.sender)
    per_addr = [collect_address_extra(a, puzzles, args.max_txs) for a in addresses]

    all_op_returns: list[dict] = []
    all_puzzle: list[dict] = []
    hit_log: list[str] = []
    sender_funding: list[dict] = []

    for item in per_addr:
        addr = item["address"]
        if addr == args.sender:
            sender_funding = item["funding_sources_oldest_tx"]
        for op in item["op_returns"]:
            rec = {**op, "address": addr}
            # find payee in same tx
            full = get_json(f"{BASE}/tx/{op['txid']}")
            payees = [
                v.get("scriptpubkey_address")
                for v in full["vout"]
                if v.get("scriptpubkey_address") and not (v.get("scriptpubkey") or "").startswith("6a")
            ]
            rec["payee"] = payees[0] if payees else None
            all_op_returns.append(rec)
            for h in op.get("hits", []):
                hit_log.append(f"{addr} tx {op['txid'][:16]}… {h}")
        all_puzzle.extend({**p, "from_addr": addr} for p in item["puzzle_payments"])

    all_op_returns.sort(key=lambda x: (x.get("block") or 0, x["address"]))

    report = {
        "primary_sender": args.sender,
        "addresses": addresses,
        "per_address": per_addr,
        "all_op_returns": all_op_returns,
        "all_puzzle_payments": all_puzzle,
        "aranyn_or_watch_hits": hit_log,
        "sender_funding": sender_funding,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(OUT_MD.read_text())
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
