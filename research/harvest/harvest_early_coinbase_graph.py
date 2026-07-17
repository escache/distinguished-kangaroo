#!/usr/bin/env python3
"""Graph-based ECDSA harvest from early 50 BTC coinbase UTXO trees."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from dataclasses import asdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from research.harvest.harvest_early_coinbase_sigs import (
    BASE,
    BLOCK1_R,
    SigRecord,
    analyze,
    get_json,
    legacy_sighash,
    normalize_pubkey_from_script,
    output_pubkey,
    parse_der_sig,
    p2pkh,
)

COINBASE_OUT = 0


def harvest_graph(wallets: list[dict], max_depth: int = 8, max_nodes: int = 800) -> list[SigRecord]:
    # seed UTXOs: each coinbase vout0
    seeds: dict[str, dict] = {}  # utxo key -> wallet meta
    for w in wallets:
        pub = w.get("pubkey_compressed")
        if not pub:
            tx = get_json(f"{BASE}/tx/{w['coinbase_txid']}")
            pub = normalize_pubkey_from_script(tx["vout"][0].get("scriptpubkey", ""))
        if not pub:
            continue
        key = f"{w['coinbase_txid']}:{COINBASE_OUT}"
        seeds[key] = {**w, "pubkey_compressed": pub, "p2pkh_address": w.get("p2pkh_address") or p2pkh(pub)}

    queue: deque[tuple[str, int, int]] = deque()  # utxo_key, depth, mined_block
    for key, w in seeds.items():
        queue.append((key, 0, w["block"]))

    seen_utxo: set[str] = set()
    seen_tx: set[str] = set()
    records: list[SigRecord] = []
    sig_seen: set[tuple[str, int]] = set()
    prev_cache: dict[str, dict] = {}
    nodes = 0

    def prev_tx(txid: str) -> dict:
        if txid not in prev_cache:
            prev_cache[txid] = get_json(f"{BASE}/tx/{txid}")
        return prev_cache[txid]

    while queue and nodes < max_nodes:
        utxo_key, depth, mined_block = queue.popleft()
        if utxo_key in seen_utxo:
            continue
        seen_utxo.add(utxo_key)
        prev_txid, prev_vout = utxo_key.split(":")
        prev_vout = int(prev_vout)

        try:
            osp = get_json(f"{BASE}/tx/{prev_txid}/outspend/{prev_vout}")
        except Exception:
            continue
        if not osp.get("spent"):
            continue
        spend_txid = osp["txid"]
        if spend_txid in seen_tx:
            continue
        seen_tx.add(spend_txid)
        nodes += 1

        try:
            tx = get_json(f"{BASE}/tx/{spend_txid}")
        except Exception:
            continue

        for vi, vin in enumerate(tx.get("vin", [])):
            if vin.get("is_coinbase"):
                continue
            vk = f"{vin['txid']}:{vin['vout']}"
            seed = seeds.get(vk)
            if not seed:
                continue
            default_pub = seed["pubkey_compressed"]
            default_addr = seed.get("p2pkh_address") or ""
            default_mined = seed["block"]

            ss = vin.get("scriptsig") or ""
            parsed = parse_der_sig(ss)
            if not parsed:
                continue
            r, s, stype = parsed
            sk = (spend_txid, vi)
            if sk in sig_seen:
                continue
            sig_seen.add(sk)
            try:
                pvo = prev_tx(vin["txid"])["vout"][vin["vout"]]
                spk = pvo.get("scriptpubkey") or ""
                z = legacy_sighash(tx, vi, spk, stype)
            except Exception:
                z = 0
            records.append(
                SigRecord(
                    mined_block=default_mined,
                    pubkey=default_pub,
                    address=default_addr,
                    txid=spend_txid,
                    vin=vi,
                    block_height=tx.get("status", {}).get("block_height"),
                    r=hex(r),
                    s=hex(s),
                    z=hex(z) if z else "0x0",
                    sighash_type=stype,
                    prev_txid=vin["txid"],
                    prev_vout=vin["vout"],
                )
            )

        if depth >= max_depth:
            continue
        for i in range(len(tx.get("vout", []))):
            child = f"{spend_txid}:{i}"
            if child not in seen_utxo:
                queue.append((child, depth + 1, mined_block))
        time.sleep(0.06)

    return records


def find_consolidation_txs(wallets: list[dict]) -> list[dict]:
    coinbase_txids = {w["coinbase_txid"] for w in wallets}
    by_tx: dict[str, list[int]] = {}
    for w in wallets:
        stx = w.get("spent_txid")
        if not stx:
            continue
        by_tx.setdefault(stx, []).append(w["block"])
    out = []
    for txid, blocks in sorted(by_tx.items(), key=lambda x: -len(x[1])):
        if len(blocks) < 2:
            continue
        try:
            tx = get_json(f"{BASE}/tx/{txid}")
            cb_inputs = sum(1 for v in tx["vin"] if v["txid"] in coinbase_txids)
        except Exception:
            cb_inputs = 0
        out.append(
            {
                "txid": txid,
                "mined_blocks": sorted(blocks),
                "wallet_count": len(blocks),
                "coinbase_inputs_matched": cb_inputs,
                "vin_count": len(tx.get("vin", [])) if tx else None,
                "block": tx.get("status", {}).get("block_height") if tx else None,
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", type=Path, default=Path("output/early_50btc_spent_scan.json"))
    ap.add_argument("-o", "--output", type=Path, default=Path("output/early_coinbase_sig_harvest.json"))
    ap.add_argument("--max-depth", type=int, default=7)
    ap.add_argument("--max-nodes", type=int, default=600)
    args = ap.parse_args()

    scan = json.loads(args.input.read_text())
    wallets = scan.get("spent_enriched", scan["spent"])

    consolidations = find_consolidation_txs(wallets)
    records = harvest_graph(wallets, max_depth=args.max_depth, max_nodes=args.max_nodes)
    analysis = analyze(records)

    # r proximity to block1
    near_r = []
    for rec in records:
        rv = int(rec.r, 16)
        if rv == BLOCK1_R:
            near_r.append(asdict(rec))
        elif abs(rv - BLOCK1_R) < 2**200:
            near_r.append({**asdict(rec), "note": "same_top_56_bits"})

    out = {
        "summary": {
            "wallets": len(wallets),
            "total_signatures": len(records),
            "nonce_reuse_groups": len(analysis["nonce_reuse"]),
            "cross_wallet_reuse": sum(1 for x in analysis["nonce_reuse"] if x["cross_wallet"]),
            "recovered_keys": len(analysis.get("recovered_keys", [])),
            "block1_r_hits": len(analysis["block1_r_hits"]),
            "consolidation_txs": len(consolidations),
        },
        "consolidations": consolidations,
        "analysis": analysis,
        "signatures": [asdict(r) for r in records],
    }
    args.output.write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
