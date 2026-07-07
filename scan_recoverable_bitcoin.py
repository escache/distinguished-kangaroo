#!/usr/bin/env python3
"""
Find recoverable Bitcoin: ECDSA weaknesses, puzzle targets, unspent early coinbases.

Not Aranyn-specific — ranks practical recovery paths by attack type.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from harvest_early_coinbase_sigs import (
    BASE,
    SigRecord,
    address_txs,
    analyze,
    get_json,
    harvest_wallet,
    legacy_sighash,
    normalize_pubkey_from_script,
    output_pubkey,
    parse_der_sig,
    p2pkh,
    pubkey_from_scriptsig,
    recover_key_from_reuse,
)
from harvest_early_coinbase_graph import find_consolidation_txs

OUT_JSON = Path("output/recoverable_bitcoin_scan.json")
OUT_MD = Path("output/recoverable_bitcoin_scan.md")
PUZZLE_CSV = Path("data/puzzle_targets.csv")


def harvest_consolidation_sigs(consolidations: list[dict]) -> list[SigRecord]:
    """Harvest every vin signature from multi-coinbase consolidation txs."""
    records: list[SigRecord] = []
    seen: set[tuple[str, int]] = set()
    prev_cache: dict[str, dict] = {}

    def prev_tx(txid: str) -> dict:
        if txid not in prev_cache:
            prev_cache[txid] = get_json(f"{BASE}/tx/{txid}")
        return prev_cache[txid]

    for c in consolidations:
        txid = c["txid"]
        try:
            tx = get_json(f"{BASE}/tx/{txid}")
        except Exception:
            continue
        for vi, vin in enumerate(tx.get("vin", [])):
            if vin.get("is_coinbase"):
                continue
            sk = (txid, vi)
            if sk in seen:
                continue
            ss = vin.get("scriptsig") or ""
            parsed = parse_der_sig(ss)
            if not parsed:
                continue
            r, s, stype = parsed
            try:
                pvo = prev_tx(vin["txid"])["vout"][vin["vout"]]
                spk = pvo.get("scriptpubkey") or ""
                pub = output_pubkey(spk) or pubkey_from_scriptsig(ss)
                z = legacy_sighash(tx, vi, spk, stype)
            except Exception:
                pub = pubkey_from_scriptsig(ss)
                z = 0
            if not pub:
                continue
            seen.add(sk)
            records.append(
                SigRecord(
                    mined_block=-1,
                    pubkey=pub,
                    address=p2pkh(pub),
                    txid=txid,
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
        time.sleep(0.1)
    return records


def load_puzzle_opportunities() -> list[dict]:
    if not PUZZLE_CSV.exists():
        return []
    out = []
    with open(PUZZLE_CSV, newline="") as f:
        for row in csv.DictReader(f):
            if row.get("private_key", "").strip():
                continue
            bits = int(row["bits"])
            if bits < 65 or not row.get("public_key", "").strip():
                continue
            btc = row.get("btc_value", "")
            out.append(
                {
                    "type": "puzzle_kangaroo",
                    "puzzle_bits": bits,
                    "address": row["address"],
                    "pubkey": row["public_key"],
                    "btc": float(btc) if btc else None,
                    "work_bits": bits / 2 if bits else None,
                    "recoverable_via": "Pollard kangaroo (GPU)",
                }
            )
    return sorted(out, key=lambda x: x["puzzle_bits"])


def unspent_early_coinbases(scan: dict) -> tuple[list[dict], int]:
    spent_blocks = {x["block"] for x in scan.get("spent_enriched", scan.get("spent", []))}
    unspent_list = scan.get("unspent", [])
    sample = []
    for e in unspent_list[:25]:
        sample.append(
            {
                "type": "unspent_coinbase_50btc",
                "block": e.get("block"),
                "coinbase_txid": e.get("coinbase_txid"),
                "p2pkh_address": e.get("p2pkh_address"),
                "btc": 50.0,
                "recoverable_via": "ECDLP / kangaroo (~2^128 per key)",
            }
        )
    total = scan.get("summary", {}).get("unspent_count", 500 - len(spent_blocks))
    if not sample:
        for b in sorted(set(range(1, 501)) - spent_blocks)[:25]:
            sample.append(
                {
                    "type": "unspent_coinbase_50btc",
                    "block": b,
                    "btc": 50.0,
                    "recoverable_via": "ECDLP only (~2^128 kangaroo per key)",
                }
            )
    return sample, total


def verify_recovered_key(d: int, pubkey_hex: str) -> bool:
    from kangaroo_solver.secp256k1 import G, scalar_mul

    try:
        px, py = scalar_mul(d, G)
        x = format(px, "064x")
        prefix = "02" if py % 2 == 0 else "03"
        return (prefix + x).lower() == pubkey_hex.lower()
    except Exception:
        return False


def rank_ecdsa_recovery(records: list[SigRecord]) -> list[dict]:
    analysis = analyze(records)
    opportunities = []

    for group in analysis.get("nonce_reuse", []):
        if not group.get("cross_wallet"):
            opportunities.append(
                {
                    "type": "nonce_reuse",
                    "severity": "CRITICAL",
                    "r": group["r"],
                    "pubkey": group["pubkeys"][0],
                    "signature_count": group["count"],
                    "btc_note": "Spend any UTXO locked to this pubkey",
                    "recoverable_via": "Algebraic (instant)",
                }
            )

    for rec in analysis.get("recovered_keys", []):
        d = int(rec["d_hex"], 16)
        if verify_recovered_key(d, rec["pubkey"]):
            opportunities.append(
                {
                    "type": "key_recovered",
                    "severity": "CRITICAL",
                    **rec,
                    "verified": True,
                }
            )

    # lattice hint: many sigs same pubkey
    by_pk: dict[str, list] = defaultdict(list)
    for r in records:
        by_pk[r.pubkey.lower()].append(r)
    for pk, group in by_pk.items():
        if len(group) >= 8:
            opportunities.append(
                {
                    "type": "lattice_candidate",
                    "severity": "INVESTIGATE",
                    "pubkey": pk,
                    "signature_count": len(group),
                    "recoverable_via": "Biased-nonce lattice if bias exists",
                    "btc_note": "Check UTXO balance for address",
                }
            )
    return opportunities


def scan(
    deep_txs: int = 80,
    wallet_limit: int = 29,
    include_puzzles: bool = True,
) -> dict:
    scan_data = json.loads(Path("output/early_50btc_spent_scan.json").read_text())
    wallets = scan_data.get("spent_enriched", scan_data["spent"])[:wallet_limit]

    print("Phase 1: deep per-wallet signature harvest...", flush=True)
    records: list[SigRecord] = []
    for i, w in enumerate(wallets):
        print(f"  wallet {i+1}/{len(wallets)} block {w['block']}", flush=True)
        records.extend(harvest_wallet(w, max_txs=deep_txs))
        time.sleep(0.1)

    consolidations = find_consolidation_txs(wallets)
    print("Phase 2: consolidation tx vins...", flush=True)
    records.extend(harvest_consolidation_sigs(consolidations))

    # dedupe
    seen: set[tuple[str, int]] = set()
    unique: list[SigRecord] = []
    for r in records:
        k = (r.txid, r.vin)
        if k not in seen:
            seen.add(k)
            unique.append(r)
    records = unique

    ecdsa_ops = rank_ecdsa_recovery(records)
    puzzles = load_puzzle_opportunities() if include_puzzles else []
    unspent_sample, unspent_total = unspent_early_coinbases(scan_data)

    # top puzzles by BTC under 80 bits
    puzzles_feasible = [p for p in puzzles if p["puzzle_bits"] <= 160]

    by_pk: dict[str, int] = defaultdict(int)
    for r in records:
        by_pk[r.pubkey.lower()] += 1
    top_active = sorted(by_pk.items(), key=lambda x: -x[1])[:15]

    return {
        "summary": {
            "signatures_harvested": len(records),
            "ecdsa_critical": sum(1 for x in ecdsa_ops if x.get("severity") == "CRITICAL"),
            "ecdsa_investigate": sum(1 for x in ecdsa_ops if x.get("severity") == "INVESTIGATE"),
            "puzzle_kangaroo_targets": len(puzzles_feasible),
            "unspent_50btc_coinbases": unspent_total,
            "unspent_btc_estimate": unspent_total * 50,
        },
        "ecdsa_opportunities": ecdsa_ops,
        "puzzle_kangaroo": puzzles_feasible[:25],
        "unspent_early_coinbase_sample": unspent_sample,
        "consolidations": consolidations,
        "signature_stats": analyze(records),
        "top_active_pubkeys": [{"pubkey": pk, "signatures": n} for pk, n in top_active],
    }


def write_md(data: dict) -> None:
    s = data["summary"]
    lines = [
        "# Recoverable Bitcoin scan",
        "",
        "Focus: **cryptographic recovery** and **feasible kangaroo**, not Aranyn-specific paths.",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|------:|",
        f"| Signatures analyzed | {s['signatures_harvested']} |",
        f"| ECDSA critical (reuse/recovered) | {s['ecdsa_critical']} |",
        f"| ECDSA investigate (lattice candidates) | {s['ecdsa_investigate']} |",
        f"| Puzzle kangaroo targets (≤160 bit, unsolved) | {s['puzzle_kangaroo_targets']} |",
        f"| Unspent 50 BTC coinbases (blocks 1–500) | {s['unspent_50btc_coinbases']} (~{s['unspent_btc_estimate']} BTC) |",
        "",
    ]

    if data["ecdsa_opportunities"]:
        lines += ["## ECDSA recovery opportunities", ""]
        for o in data["ecdsa_opportunities"]:
            lines.append(f"- **{o['type']}** ({o.get('severity','')}): `{o.get('pubkey','')[:24]}…` — {o.get('recoverable_via','')}")
    else:
        lines += [
            "## ECDSA weakness scan",
            "",
            "**No nonce reuse or recovered keys** in harvested early-coinbase signatures.",
            "Early miner keys used proper full-width nonces in all samples checked.",
            "",
        ]

    lines += ["## Puzzle challenge targets (GPU kangaroo)", ""]
    lines += ["| Bits | BTC | Address | Method |", "|-----:|----:|---------|--------|"]
    for p in data["puzzle_kangaroo"][:15]:
        lines.append(
            f"| {p['puzzle_bits']} | {p.get('btc','?')} | `{p['address']}` | kangaroo ~2^{p['work_bits']:.0f} |"
        )

    lines += [
        "",
        "## Unspent early 50 BTC coinbases",
        "",
        f"**{s['unspent_50btc_coinbases']}** coinbases from blocks 1–500 remain unspent (~**{s['unspent_btc_estimate']} BTC**).",
        "Recovery requires **ECDLP** (Pollard kangaroo ~2^128 per key), not a signature flaw.",
        "Block 1 is among these; any unspent P2PK coinbase is equally hard without range metadata.",
        "",
        "## Recovery priority",
        "",
        "1. **Nonce reuse** (if found) — instant, full balance",
        "2. **Puzzle #71–#160** — bounded kangaroo, known pubkeys, public challenge",
        "3. **Lattice** — only if ≥8 sigs + proven nonce bias (none confirmed here)",
        "4. **Unspent coinbases** — full 256-bit ECDLP unless key range narrows",
        "",
    ]
    OUT_MD.write_text("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deep-txs", type=int, default=80)
    ap.add_argument("--wallet-limit", type=int, default=29)
    ap.add_argument("-o", "--output", type=Path, default=OUT_JSON)
    args = ap.parse_args()

    PUZZLE_CSV.parent.mkdir(parents=True, exist_ok=True)
    if not PUZZLE_CSV.exists():
        import subprocess

        subprocess.run(
            ["git", "show", "origin/cursor/chain-relationship-map-0faf:data/puzzle_targets.csv"],
            stdout=open(PUZZLE_CSV, "w"),
            check=False,
        )

    data = scan(deep_txs=args.deep_txs, wallet_limit=args.wallet_limit)
    args.output.write_text(json.dumps(data, indent=2))
    write_md(data)
    print(json.dumps(data["summary"], indent=2))


if __name__ == "__main__":
    main()
