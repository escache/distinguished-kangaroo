#!/usr/bin/env python3
"""Scan all 160 Bitcoin puzzle addresses for encoded messages (offline + on-chain)."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles

BASE = "https://mempool.space/api"
OUT = Path("output/puzzle160_message_scan.json")

ARANYN_MSG = (
    b"Aranyn is backed by the wallet with private key used as manual nonce "
    b"in this DER signature."
)
PUZZLE_PATTERNS = {
    "aranyn": "4172616e796e",
    "manual_nonce": "6d616e75616c206e6f6e6365",
    "any_relation": "616e792072656c6174696f6e",
    "r_coord": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "signer_pub": "fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
    "der_r": "304502210096b538e8",
}


def get_json(url: str, retries: int = 4) -> dict | list:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "puzzle160-scan/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)
    raise RuntimeError("unreachable")


def parse_op_return(script_hex: str) -> bytes:
    h = script_hex.lower()
    if not h.startswith("6a"):
        return b""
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
        elif op == 0x4D:
            ln = int(rest[i : i + 4], 16)
            i += 4
            chunks.append(bytes.fromhex(rest[i : i + ln * 2]))
            i += ln * 2
        else:
            break
    return b"".join(chunks)


def ascii_score(data: bytes) -> float:
    if not data:
        return 0.0
    return sum(32 <= b < 127 or b in (9, 10, 13) for b in data) / len(data)


def offline_scan(puzzles) -> list[dict]:
    results = []
    for p in puzzles:
        rec = {"puzzle": p.number, "address": p.address, "hits": []}
        blobs = {
            "address": p.address.encode(),
            "hash160": bytes.fromhex(p.hash160),
            "pubkey": bytes.fromhex(p.public_key[2:]) if p.public_key else b"",
        }
        for label, data in blobs.items():
            hx = data.hex()
            for pname, pat in PUZZLE_PATTERNS.items():
                if pat in hx:
                    rec["hits"].append({"field": label, "pattern": pname})
            for needle in (ARANYN_MSG, b"Aranyn", b"any relation", b"manual nonce"):
                if needle in data:
                    rec["hits"].append({"field": label, "ascii": needle.decode("utf-8", errors="replace")})
            if data and ascii_score(data) > 0.85 and len(data) >= 8:
                try:
                    txt = data.decode("utf-8")
                    if txt.isprintable():
                        rec["hits"].append({"field": label, "readable_ascii": txt[:120]})
                except UnicodeDecodeError:
                    pass
        results.append(rec)
    return results


def fetch_address_stats(addr: str) -> dict:
    info = get_json(f"{BASE}/address/{addr}")
    chain = info.get("chain_stats", {})
    return {
        "tx_count": chain.get("tx_count", 0),
        "funded": chain.get("funded_txo_count", 0),
        "spent": chain.get("spent_txo_count", 0),
        "balance": chain.get("funded_txo_sum", 0) - chain.get("spent_txo_sum", 0),
    }


def scan_address_txs(puzzle_num: int, addr: str, max_txs: int = 30) -> dict:
    """Scan recent txs for OP_RETURN and puzzle hex patterns."""
    txs_meta = get_json(f"{BASE}/address/{addr}/txs")
    txids = [t["txid"] for t in txs_meta[:max_txs]]
    op_returns: list[dict] = []
    pattern_hits: list[dict] = []

    for txid in txids:
        time.sleep(0.12)
        tx = get_json(f"{BASE}/tx/{txid}")
        blob = json.dumps(tx).lower()
        for pname, pat in PUZZLE_PATTERNS.items():
            if pat in blob:
                pattern_hits.append({"txid": txid, "pattern": pname})

        for idx, vout in enumerate(tx.get("vout", [])):
            if vout.get("scriptpubkey_type") != "op_return":
                continue
            hx = vout.get("scriptpubkey", "")
            raw = parse_op_return(hx)
            entry = {
                "txid": txid,
                "vout": idx,
                "payload_hex": raw.hex(),
                "len": len(raw),
            }
            if ascii_score(raw) > 0.6:
                entry["text"] = raw.decode("utf-8", errors="replace")
            op_returns.append(entry)

    return {
        "puzzle": puzzle_num,
        "address": addr,
        "txs_scanned": len(txids),
        "op_returns": op_returns,
        "pattern_hits": pattern_hits,
    }


def main() -> int:
    puzzles = load_puzzles()
    print(f"Loaded {len(puzzles)} puzzle targets", flush=True)

    offline = offline_scan(puzzles)
    offline_hits = [r for r in offline if r["hits"]]
    print(f"Offline encoding hits: {len(offline_hits)}", flush=True)

    onchain_stats: list[dict] = []
    active: list[dict] = []
    errors: list[dict] = []

    for i, p in enumerate(puzzles):
        if i % 20 == 0:
            print(f"  address stats {i}/{len(puzzles)}", flush=True)
        time.sleep(0.15)
        try:
            st = fetch_address_stats(p.address)
            rec = {"puzzle": p.number, "address": p.address, **st}
            onchain_stats.append(rec)
            if st["tx_count"] > 0:
                active.append(rec)
        except Exception as e:
            errors.append({"puzzle": p.number, "address": p.address, "error": str(e)})

    print(f"Addresses with txs: {len(active)}", flush=True)

    # Deep-scan: all with txs, cap scan depth by tx volume
    chain_scans: list[dict] = []
    for i, rec in enumerate(sorted(active, key=lambda x: x["tx_count"])):
        n = rec["puzzle"]
        addr = rec["address"]
        max_tx = 50 if rec["tx_count"] <= 50 else 15
        print(f"  deep scan #{n} ({i+1}/{len(active)}) tx_count={rec['tx_count']}", flush=True)
        time.sleep(0.2)
        try:
            chain_scans.append(scan_address_txs(n, addr, max_txs=max_tx))
        except Exception as e:
            errors.append({"puzzle": n, "address": addr, "deep_scan_error": str(e)})

    all_op = []
    all_pat = []
    for s in chain_scans:
        all_op.extend({**o, "puzzle": s["puzzle"], "address": s["address"]} for o in s["op_returns"])
        all_pat.extend({**h, "puzzle": s["puzzle"], "address": s["address"]} for h in s["pattern_hits"])

    # Dedupe readable OP_RETURN messages
    unique_texts: dict[str, list] = {}
    for op in all_op:
        key = op.get("text") or op.get("payload_hex", "")[:64]
        unique_texts.setdefault(key, []).append(op["puzzle"])

    report = {
        "summary": {
            "puzzles_total": len(puzzles),
            "offline_hits": len(offline_hits),
            "addresses_with_txs": len(active),
            "addresses_deep_scanned": len(chain_scans),
            "op_return_total": len(all_op),
            "op_return_unique_payloads": len(unique_texts),
            "puzzle_pattern_hits": len(all_pat),
            "errors": len(errors),
        },
        "offline_hits": offline_hits,
        "onchain_stats": onchain_stats,
        "chain_scans": chain_scans,
        "unique_op_return_texts": [
            {"payload": k, "puzzles": v[:20], "count": len(v)}
            for k, v in sorted(unique_texts.items(), key=lambda x: -len(x[1]))[:50]
        ],
        "aranyn_pattern_hits": [h for h in all_pat if h["pattern"] in ("aranyn", "manual_nonce", "r_coord", "signer_pub", "der_r")],
        "errors": errors,
    }

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {OUT}", flush=True)
    print(f"OP_RETURN payloads: {len(all_op)}", flush=True)
    print(f"Aranyn/puzzle sig pattern hits: {len(report['aranyn_pattern_hits'])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
