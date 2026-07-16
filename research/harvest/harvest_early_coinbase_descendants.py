#!/usr/bin/env python3
"""Extend coinbase UTXO trees: harvest all descendant spend signatures."""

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
    SigRecord,
    analyze,
    get_json,
    legacy_sighash,
    normalize_pubkey_from_script,
    output_pubkey,
    parse_der_sig,
    p2pkh,
    pubkey_from_scriptsig,
)


def harvest_descendants(
    wallets: list[dict],
    max_depth: int = 10,
    max_nodes: int = 1200,
) -> list[SigRecord]:
    records: list[SigRecord] = []
    sig_seen: set[tuple[str, int]] = set()
    prev_cache: dict[str, dict] = {}

    # wallet lookup by coinbase txid
    by_coinbase = {w["coinbase_txid"]: w for w in wallets}

    def prev_tx(txid: str) -> dict:
        if txid not in prev_cache:
            prev_cache[txid] = get_json(f"{BASE}/tx/{txid}")
        return prev_cache[txid]

    def add_sig(tx, vi, vin, mined_block, pubkey, addr):
        sk = (tx["txid"], vi)
        if sk in sig_seen:
            return
        ss = vin.get("scriptsig") or ""
        parsed = parse_der_sig(ss)
        if not parsed:
            return
        r, s, stype = parsed
        sig_seen.add(sk)
        try:
            pvo = prev_tx(vin["txid"])["vout"][vin["vout"]]
            z = legacy_sighash(tx, vi, pvo.get("scriptpubkey") or "", stype)
        except Exception:
            z = 0
        records.append(
            SigRecord(
                mined_block=mined_block,
                pubkey=pubkey,
                address=addr,
                txid=tx["txid"],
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

    # seed queue with each coinbase outpoint
    queue: deque[tuple[str, int, int | None]] = deque()
    for w in wallets:
        pub = w.get("pubkey_compressed")
        if not pub:
            tx = get_json(f"{BASE}/tx/{w['coinbase_txid']}")
            pub = normalize_pubkey_from_script(tx["vout"][0].get("scriptpubkey", ""))
        if pub:
            w = {**w, "pubkey_compressed": pub, "p2pkh_address": w.get("p2pkh_address") or p2pkh(pub)}
        queue.append((f"{w['coinbase_txid']}:0", 0, w["block"]))

    seen_utxo: set[str] = set()
    nodes = 0

    while queue and nodes < max_nodes:
        utxo, depth, mined_block = queue.popleft()
        if utxo in seen_utxo:
            continue
        seen_utxo.add(utxo)
        ptxid, pvout = utxo.split(":")
        pvout = int(pvout)

        try:
            osp = get_json(f"{BASE}/tx/{ptxid}/outspend/{pvout}")
        except Exception:
            continue
        if not osp.get("spent"):
            continue
        spend_txid = osp["txid"]
        nodes += 1
        try:
            tx = get_json(f"{BASE}/tx/{spend_txid}")
        except Exception:
            continue

        for vi, vin in enumerate(tx.get("vin", [])):
            if vin.get("is_coinbase"):
                continue
            if vin["txid"] != ptxid or vin["vout"] != pvout:
                continue
            # determine key for this input
            pub = None
            addr = ""
            mb = mined_block
            if vin["txid"] in by_coinbase and vin["vout"] == 0:
                w = by_coinbase[vin["txid"]]
                pub = w.get("pubkey_compressed")
                addr = w.get("p2pkh_address", "")
                mb = w["block"]
            else:
                try:
                    pvo = prev_tx(vin["txid"])["vout"][vin["vout"]]
                    pub = output_pubkey(pvo.get("scriptpubkey") or "") or pubkey_from_scriptsig(
                        vin.get("scriptsig") or ""
                    )
                    if pub:
                        addr = p2pkh(pub)
                except Exception:
                    pub = pubkey_from_scriptsig(vin.get("scriptsig") or "")
            if pub:
                add_sig(tx, vi, vin, mb or 0, pub, addr)

        if depth >= max_depth:
            continue
        for i in range(len(tx.get("vout", []))):
            queue.append((f"{spend_txid}:{i}", depth + 1, mined_block))
        time.sleep(0.05)

    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", type=Path, default=Path("output/early_50btc_spent_scan.json"))
    ap.add_argument("-o", "--output", type=Path, default=Path("output/early_coinbase_sig_harvest.json"))
    ap.add_argument("--max-depth", type=int, default=10)
    ap.add_argument("--max-nodes", type=int, default=800)
    args = ap.parse_args()

    args = ap.parse_args()

    scan = json.loads(args.input.read_text())
    wallets = scan.get("spent_enriched", scan["spent"])

    from research.harvest.harvest_early_coinbase_graph import find_consolidation_txs

    records = harvest_descendants(wallets, max_depth=args.max_depth, max_nodes=args.max_nodes)
    print(f"Harvested {len(records)} signatures from UTXO trees", flush=True)
    analysis = analyze(records)

    out = {
        "summary": {
            "wallets": len(wallets),
            "total_signatures": len(records),
            "nonce_reuse_groups": len(analysis["nonce_reuse"]),
            "cross_wallet_reuse": sum(1 for x in analysis["nonce_reuse"] if x["cross_wallet"]),
            "recovered_keys": len(analysis.get("recovered_keys", [])),
            "block1_r_hits": len(analysis["block1_r_hits"]),
            "consolidation_txs": len(find_consolidation_txs(wallets)),
        },
        "consolidations": find_consolidation_txs(wallets),
        "analysis": analysis,
        "signatures": [asdict(r) for r in records],
    }
    args.output.write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
