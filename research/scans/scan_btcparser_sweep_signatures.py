#!/usr/bin/env python3
"""Full BTCparser sweep signature cross-check against recovery method battery.

Phases:
  1. Seed sweep txs — 6 known consolidations + first-spend txs from awakened coinbases
  2. Parser2 — per-block address flows (≥200 BTC in or out)
  3. Parser3 — 100-block rolling flows (≥1000 BTC total)
  4. Harvest ALL vin DER signatures from sweep txs + downstream UTXO walks
  5. Run recovery method battery per pubkey / sweep cluster
  6. Rank hits by method × BTC at stake × cluster

Usage:
  python3 scan_btcparser_sweep_signatures.py
  python3 scan_btcparser_sweep_signatures.py --quick   # consolidations only
  python3 scan_btcparser_sweep_signatures.py --parser2-blocks 20
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from research.harvest.harvest_early_coinbase_sigs import (
    BLOCK1_R,
    SIGNER_PUB,
    SigRecord,
    analyze,
    legacy_sighash,
    output_pubkey,
    parse_der_sig,
    p2pkh,
    pubkey_from_scriptsig,
    recover_key_from_reuse,
)
from research.chain.multi_esplora import DEFAULT_BASES, MultiEsplora
from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, TRAILING_138
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import N

OUT_JSON = Path("output/btcparser_sweep_signatures.json")
OUT_MD = Path("output/btcparser_sweep_signatures.md")

BTCPARSER_FEEDS = (
    "https://btcparser.com/1/",
    "https://btcparser.com/2/",
    "https://btcparser.com/3/",
)
CONSOLIDATION_JSON = Path("output/early_coinbase_sig_harvest.json")
EARLY_SCAN = Path("output/early_50btc_spent_scan.json")
PUZZLE_CSV = Path("solver_data/puzzle_targets.csv")

PARSER2_SATS = 200 * 100_000_000
PARSER3_SATS = 1_000 * 100_000_000
PARSER3_WINDOW = 100
LATTICE_MIN_SIGS = 8
LOW_BIT_THRESHOLD = 240

LOW71 = TRAILING_138 & ((1 << 71) - 1)
REST106 = TRAILING_138 & ((1 << 106) - 1)
ARANYN_HEX = {
    "block1_r": format(BLOCK1_R, "064x"),
    "signer_x": SIGNER_PUB[2:],
    "trailing_138": format(TRAILING_138, "034x"),
    "trailing_71": format(LOW71, "018x"),
    "rest106": format(REST106, "027x"),
}

RANGE_CENTERS = {
    "TRAILING_138": TRAILING_138,
    "LOW71": LOW71,
    "REST106": REST106,
    "XOR_distances": 0x55536FB,
}

ADDR_RE = re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")


@dataclass
class SweepTx:
    txid: str
    block: int | None
    source: str
    cluster_id: str
    vin_count: int = 0
    vout_count: int = 0
    total_out_sats: int = 0
    payout_addresses: list[str] = field(default_factory=list)


@dataclass
class RankedHit:
    priority: int
    severity: str
    method: str
    summary: str
    btc_at_stake: float | None
    sweep_cluster: str
    pubkey: str | None = None
    address: str | None = None
    detail: dict = field(default_factory=dict)


# --- API helpers -------------------------------------------------------------

def fetch_btcparser_feed(url: str, timeout: float = 20.0) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "btcparser-sweep-sigs/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def load_known_consolidations() -> list[SweepTx]:
    sweeps: list[SweepTx] = []
    for path in (CONSOLIDATION_JSON, Path("output/recoverable_bitcoin_scan.json")):
        if not path.is_file():
            continue
        data = json.loads(path.read_text())
        for c in data.get("consolidations", []):
            txid = c["txid"]
            sweeps.append(
                SweepTx(
                    txid=txid,
                    block=c.get("block"),
                    source="known_consolidation",
                    cluster_id=f"consolidation_{c.get('block', txid[:8])}",
                    vin_count=c.get("vin_count", 0),
                )
            )
    return sweeps


# --- Sweep discovery ---------------------------------------------------------

def load_awakened_first_spends() -> list[SweepTx]:
    if not EARLY_SCAN.is_file():
        return []
    scan = json.loads(EARLY_SCAN.read_text())
    out: list[SweepTx] = []
    for row in scan.get("spent", []):
        txid = row.get("spent_txid")
        if not txid:
            continue
        out.append(
            SweepTx(
                txid=txid,
                block=row.get("spend_block_height"),
                source="awakened_first_spend",
                cluster_id=f"awakened_block_{row.get('block')}",
            )
        )
    return out


def dedupe_sweeps(sweeps: list[SweepTx]) -> list[SweepTx]:
    seen: set[str] = set()
    out: list[SweepTx] = []
    for s in sweeps:
        if s.txid in seen:
            continue
        seen.add(s.txid)
        out.append(s)
    return out


def enrich_sweep(api: MultiEsplora, sweep: SweepTx, tx_cache: dict[str, dict]) -> SweepTx:
    tx = api.tx(sweep.txid, tx_cache)
    if sweep.block is None:
        sweep.block = tx.get("status", {}).get("block_height")
    sweep.vin_count = len(tx.get("vin", []))
    sweep.vout_count = len(tx.get("vout", []))
    sweep.total_out_sats = sum(vo.get("value", 0) for vo in tx.get("vout", []))
    sweep.payout_addresses = [
        vo["scriptpubkey_address"]
        for vo in tx.get("vout", [])
        if vo.get("scriptpubkey_address")
    ]
    return sweep


def address_flows_in_block(
    api: MultiEsplora,
    height: int,
    bh_cache: dict[int, str],
    tx_cache: dict[int, list],
    prev_cache: dict[str, dict],
) -> dict[str, dict]:
    flows: dict[str, dict] = defaultdict(lambda: {"in_sats": 0, "out_sats": 0, "txids": set()})
    for tx in api.block_txs(height, bh_cache, tx_cache):
        txid = tx["txid"]
        for vo in tx.get("vout", []):
            addr = vo.get("scriptpubkey_address")
            if addr:
                flows[addr]["in_sats"] += vo.get("value", 0)
                flows[addr]["txids"].add(txid)
        for vin in tx.get("vin", []):
            if vin.get("is_coinbase"):
                continue
            pt = vin.get("txid")
            if not pt:
                continue
            try:
                pvo = api.tx(pt, prev_cache)["vout"][vin["vout"]]
                addr = pvo.get("scriptpubkey_address")
                if addr:
                    flows[addr]["out_sats"] += pvo.get("value", 0)
                    flows[addr]["txids"].add(txid)
            except (KeyError, IndexError, RuntimeError):
                pass
    return {k: {**v, "txids": sorted(v["txids"])} for k, v in flows.items()}


def discover_parser2_sweeps(
    api: MultiEsplora,
    heights: list[int],
    bh_cache: dict[int, str],
    tx_cache: dict[int, list],
    prev_cache: dict[str, dict],
) -> tuple[list[SweepTx], list[dict]]:
    sweeps: list[SweepTx] = []
    flagged: list[dict] = []
    for height in heights:
        flows = address_flows_in_block(api, height, bh_cache, tx_cache, prev_cache)
        for addr, f in flows.items():
            total = max(f["in_sats"], f["out_sats"])
            if total < PARSER2_SATS:
                continue
            flagged.append(
                {
                    "parser": 2,
                    "block": height,
                    "address": addr,
                    "in_btc": f["in_sats"] / 1e8,
                    "out_btc": f["out_sats"] / 1e8,
                    "txids": f["txids"][:10],
                }
            )
            for txid in f["txids"][:3]:
                sweeps.append(
                    SweepTx(
                        txid=txid,
                        block=height,
                        source="parser2_block_scan",
                        cluster_id=f"parser2_b{height}_{addr[:8]}",
                    )
                )
    return dedupe_sweeps(sweeps), flagged


def discover_parser3_sweeps(
    api: MultiEsplora,
    end_height: int,
    bh_cache: dict[int, str],
    tx_cache: dict[int, list],
    prev_cache: dict[str, dict],
) -> tuple[list[SweepTx], list[dict]]:
    start = max(1, end_height - PARSER3_WINDOW + 1)
    agg: dict[str, dict] = defaultdict(lambda: {"in_sats": 0, "out_sats": 0, "txids": set()})
    for height in range(start, end_height + 1):
        flows = address_flows_in_block(api, height, bh_cache, tx_cache, prev_cache)
        for addr, f in flows.items():
            agg[addr]["in_sats"] += f["in_sats"]
            agg[addr]["out_sats"] += f["out_sats"]
            agg[addr]["txids"].update(f["txids"])
        time.sleep(0.02)
    sweeps: list[SweepTx] = []
    flagged: list[dict] = []
    for addr, f in agg.items():
        total = max(f["in_sats"], f["out_sats"])
        if total < PARSER3_SATS:
            continue
        flagged.append(
            {
                "parser": 3,
                "window": f"{start}-{end_height}",
                "address": addr,
                "in_btc": f["in_sats"] / 1e8,
                "out_btc": f["out_sats"] / 1e8,
                "tx_count": len(f["txids"]),
            }
        )
        for txid in sorted(f["txids"])[:2]:
            sweeps.append(
                SweepTx(
                    txid=txid,
                    block=end_height,
                    source="parser3_window_scan",
                    cluster_id=f"parser3_{addr[:8]}",
                )
            )
    return dedupe_sweeps(sweeps), flagged


def parse_btcparser_feed(html: str, parser_id: int) -> list[str]:
    txids: list[str] = []
    for line in html.splitlines():
        for m in re.finditer(r"\b[0-9a-fA-F]{64}\b", line):
            txids.append(m.group(0).lower())
    return list(dict.fromkeys(txids))


# --- Signature harvest -------------------------------------------------------

def harvest_tx_all_vins(
    api: MultiEsplora,
    txid: str,
    *,
    cluster_id: str,
    source: str,
    tx_cache: dict[str, dict],
    prev_cache: dict[str, dict],
    seen: set[tuple[str, int]],
) -> list[SigRecord]:
    tx = api.tx(txid, tx_cache)
    records: list[SigRecord] = []

    def prev_tx(pt: str) -> dict:
        return api.tx(pt, prev_cache)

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
        pub = pubkey_from_scriptsig(ss)
        try:
            pvo = prev_tx(vin["txid"])["vout"][vin["vout"]]
            spk = pvo.get("scriptpubkey") or ""
            if not pub:
                pub = output_pubkey(spk)
            z = legacy_sighash(tx, vi, spk, stype)
            addr = pvo.get("scriptpubkey_address") or (p2pkh(pub) if pub else "")
        except Exception:
            z = 0
            addr = p2pkh(pub) if pub else ""
        if not pub:
            continue
        seen.add(sk)
        records.append(
            SigRecord(
                mined_block=-1,
                pubkey=pub,
                address=addr or "",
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
    for rec in records:
        rec.mined_block = hash((cluster_id, source)) % 10_000_000  # tag cluster in dumps
    return records


def walk_payouts(
    api: MultiEsplora,
    sweep: SweepTx,
    *,
    max_depth: int,
    max_txs_per_addr: int,
    tx_cache: dict[str, dict],
    prev_cache: dict[str, dict],
    seen: set[tuple[str, int]],
) -> list[SigRecord]:
    records: list[SigRecord] = []
    queue: deque[tuple[str, int]] = deque((a, 0) for a in sweep.payout_addresses if a)
    visited_addr: set[str] = set()
    while queue:
        addr, depth = queue.popleft()
        if addr in visited_addr or depth > max_depth:
            continue
        visited_addr.add(addr)
        try:
            txs = api.address_txs(addr, max_txs_per_addr)
        except Exception:
            continue
        for tx in txs:
            recs = harvest_tx_all_vins(
                api,
                tx["txid"],
                cluster_id=sweep.cluster_id,
                source=f"downstream_d{depth}",
                tx_cache=tx_cache,
                prev_cache=prev_cache,
                seen=seen,
            )
            records.extend(recs)
            for vo in tx.get("vout", []):
                na = vo.get("scriptpubkey_address")
                if na and na not in visited_addr:
                    queue.append((na, depth + 1))
    return records


def harvest_all_sweeps(
    api: MultiEsplora,
    sweeps: list[SweepTx],
    *,
    walk_depth: int,
    max_txs_per_addr: int,
) -> tuple[list[SigRecord], dict]:
    tx_cache: dict[str, dict] = {}
    prev_cache: dict[str, dict] = {}
    seen: set[tuple[str, int]] = set()
    all_records: list[SigRecord] = []
    stats = {"sweeps_processed": 0, "sweep_vin_sigs": 0, "downstream_sigs": 0, "unique_txs": 0}

    for i, sweep in enumerate(sweeps, 1):
        print(f"[{i}/{len(sweeps)}] harvest {sweep.txid[:16]}… ({sweep.source})", flush=True)
        enrich_sweep(api, sweep, tx_cache)
        stats["sweeps_processed"] += 1
        before = len(all_records)
        all_records.extend(
            harvest_tx_all_vins(
                api,
                sweep.txid,
                cluster_id=sweep.cluster_id,
                source=sweep.source,
                tx_cache=tx_cache,
                prev_cache=prev_cache,
                seen=seen,
            )
        )
        vin_added = len(all_records) - before
        stats["sweep_vin_sigs"] += vin_added
        before = len(all_records)
        if walk_depth > 0 and sweep.payout_addresses:
            all_records.extend(
                walk_payouts(
                    api,
                    sweep,
                    max_depth=walk_depth,
                    max_txs_per_addr=max_txs_per_addr,
                    tx_cache=tx_cache,
                    prev_cache=prev_cache,
                    seen=seen,
                )
            )
        stats["downstream_sigs"] += len(all_records) - before

    stats["unique_txs"] = len(seen)
    stats["total_signatures"] = len(all_records)
    stats["unique_pubkeys"] = len({r.pubkey.lower() for r in all_records})
    stats["api_stats"] = api.stats_summary()
    return all_records, stats


# --- Method battery ----------------------------------------------------------

def check_sequential_nonces(records: list[SigRecord]) -> list[dict]:
    """Flag pubkeys where r values look sequential (counter-like nonces)."""
    by_pk: dict[str, list[int]] = defaultdict(list)
    for r in records:
        by_pk[r.pubkey.lower()].append(int(r.r, 16))
    hits = []
    for pk, rs in by_pk.items():
        if len(rs) < 3:
            continue
        rs_sorted = sorted(rs)
        deltas = [rs_sorted[i + 1] - rs_sorted[i] for i in range(len(rs_sorted) - 1)]
        if not deltas:
            continue
        avg = sum(deltas) / len(deltas)
        if avg < N // (2**32) and max(deltas) < N // (2**24):
            hits.append(
                {
                    "pubkey": pk,
                    "sig_count": len(rs),
                    "avg_r_delta": avg,
                    "max_r_delta": max(deltas),
                    "note": "possible counter nonce — lattice/HNP candidate",
                }
            )
    return hits


def check_lattice_candidates(records: list[SigRecord]) -> list[dict]:
    by_pk: dict[str, list[SigRecord]] = defaultdict(list)
    for r in records:
        by_pk[r.pubkey.lower()].append(r)
    hits = []
    for pk, group in by_pk.items():
        if len(group) < LATTICE_MIN_SIGS:
            continue
        rs = [int(g.r, 16) for g in group]
        msb8 = [r >> 248 for r in rs]
        common = max(msb8.count(b) for b in set(msb8))
        low_r = sum(1 for r in rs if r.bit_length() < LOW_BIT_THRESHOLD)
        if common >= len(rs) * 0.6 or low_r >= 2:
            hits.append(
                {
                    "pubkey": pk,
                    "sig_count": len(group),
                    "msb8_dominant_fraction": common / len(rs),
                    "low_bit_r_count": low_r,
                    "txids": [g.txid for g in group[:12]],
                    "note": f"≥{LATTICE_MIN_SIGS} sigs + bias hint — run HNP lattice",
                }
            )
    return hits


def check_aranyn_puzzle_overlap(records: list[SigRecord]) -> list[dict]:
    hits = []
    puzzle_pubkeys = {
        p.public_key.lower(): p.number
        for p in load_puzzles()
        if p.public_key and not p.solved
    }
    for rec in records:
        pub = rec.pubkey.lower()
        x = pub[2:] if len(pub) >= 66 else ""
        detail: dict = {"pubkey": pub, "txid": rec.txid}
        flagged = False
        if int(rec.r, 16) == BLOCK1_R:
            detail["block1_r_match"] = True
            flagged = True
        if pub == PUBLIC_KEY_COMPRESSED.lower():
            detail["block1_pubkey_match"] = True
            flagged = True
        if pub == SIGNER_PUB.lower():
            detail["signer_pubkey_match"] = True
            flagged = True
        if pub in puzzle_pubkeys:
            detail["puzzle_number"] = puzzle_pubkeys[pub]
            flagged = True
        for label, hexval in ARANYN_HEX.items():
            if hexval in x or hexval in pub:
                detail[f"hex_hit_{label}"] = hexval
                flagged = True
        for n in (71, 105, 135):
            p = get_puzzle(n)
            if p and p.public_key and pub == p.public_key.lower():
                detail["puzzle_pubkey"] = n
                flagged = True
            if x:
                xi = int(x, 16)
                if p and p.range_min <= xi <= p.range_max:
                    detail[f"x_in_puzzle_{n}_range"] = True
                    flagged = True
        if flagged:
            hits.append(detail)
    return hits


def check_range_windows(records: list[SigRecord]) -> list[dict]:
    hits = []
    seen_pk: set[str] = set()
    for rec in records:
        pub = rec.pubkey.lower()
        if pub in seen_pk or len(pub) < 66:
            continue
        seen_pk.add(pub)
        x = int(pub[2:], 16)
        for label, center in RANGE_CENTERS.items():
            for bits in (40, 48, 52):
                half = 1 << (bits - 1)
                lo, hi = center - half, center + half
                if lo <= x <= hi:
                    hits.append(
                        {
                            "pubkey": pub,
                            "window": f"{label}±{bits}b",
                            "center": hex(center),
                            "note": "x-coord near range center — unproven kangaroo pairing",
                        }
                    )
    return hits


def estimate_btc_for_pubkey(pubkey: str, sweep_btc: dict[str, float]) -> float:
  return sweep_btc.get(pubkey.lower(), 0.0)


def run_method_battery(
    records: list[SigRecord],
    sweeps: list[SweepTx],
) -> tuple[dict, list[RankedHit]]:
    analysis = analyze(records)
    sequential = check_sequential_nonces(records)
    lattice = check_lattice_candidates(records)
    aranyn = check_aranyn_puzzle_overlap(records)
    range_hits = check_range_windows(records)

    sweep_btc: dict[str, float] = {}
    for s in sweeps:
        btc = s.total_out_sats / 1e8
        for rec in records:
            if rec.txid == s.txid:
                sweep_btc[rec.pubkey.lower()] = max(sweep_btc.get(rec.pubkey.lower(), 0), btc)

    ranked: list[RankedHit] = []

    for g in analysis.get("nonce_reuse", []):
        for pk in g.get("pubkeys", []):
            ranked.append(
                RankedHit(
                    priority=0,
                    severity="CRITICAL",
                    method="nonce_reuse",
                    summary=f"Nonce reuse r={g['r'][:18]}… ({g['count']} sigs)",
                    btc_at_stake=estimate_btc_for_pubkey(pk, sweep_btc) or None,
                    sweep_cluster=",".join(str(b) for b in g.get("mined_blocks", [])),
                    pubkey=pk,
                    detail=g,
                )
            )

    for rec in analysis.get("recovered_keys", []):
        ranked.append(
            RankedHit(
                priority=0,
                severity="CRITICAL",
                method="algebraic_recovery",
                summary=f"Key recovered from reuse r={rec['r'][:18]}…",
                btc_at_stake=None,
                sweep_cluster=str(rec.get("mined_block", "")),
                pubkey=rec.get("pubkey"),
                detail=rec,
            )
        )

    for hit in lattice:
        ranked.append(
            RankedHit(
                priority=1,
                severity="HIGH",
                method="lattice_candidate",
                summary=f"≥{hit['sig_count']} sigs, MSB bias {hit['msb8_dominant_fraction']:.0%}",
                btc_at_stake=estimate_btc_for_pubkey(hit["pubkey"], sweep_btc) or None,
                sweep_cluster="multi",
                pubkey=hit["pubkey"],
                detail=hit,
            )
        )

    for hit in sequential:
        ranked.append(
            RankedHit(
                priority=1,
                severity="HIGH",
                method="sequential_nonce",
                summary=f"Counter-like r deltas (avg {hit['avg_r_delta']:.2e})",
                btc_at_stake=estimate_btc_for_pubkey(hit["pubkey"], sweep_btc) or None,
                sweep_cluster="multi",
                pubkey=hit["pubkey"],
                detail=hit,
            )
        )

    if analysis.get("low_bit_r_count", 0):
        ranked.append(
            RankedHit(
                priority=2,
                severity="MEDIUM",
                method="low_bit_nonce",
                summary=f"{analysis['low_bit_r_count']} signatures with r < 2^240",
                btc_at_stake=None,
                sweep_cluster="multi",
                detail={"sample": analysis.get("low_bit_r_sample", [])[:5]},
            )
        )

    for hit in aranyn:
        ranked.append(
            RankedHit(
                priority=2,
                severity="MEDIUM",
                method="aranyn_puzzle_overlap",
                summary="Pubkey/r overlaps Aranyn or puzzle entity",
                btc_at_stake=50.0 if hit.get("block1_pubkey_match") else None,
                sweep_cluster="aranyn",
                pubkey=hit.get("pubkey"),
                detail=hit,
            )
        )

    for hit in range_hits[:20]:
        ranked.append(
            RankedHit(
                priority=3,
                severity="LOW",
                method="range_window",
                summary=f"x near {hit['window']}",
                btc_at_stake=None,
                sweep_cluster="range_hint",
                pubkey=hit.get("pubkey"),
                detail=hit,
            )
        )

    if analysis.get("block1_r_hits"):
        for hit in analysis["block1_r_hits"]:
            ranked.append(
                RankedHit(
                    priority=1,
                    severity="HIGH",
                    method="block1_r_reuse",
                    summary="Signature reuses Block1 coinbase r",
                    btc_at_stake=50.0,
                    sweep_cluster="aranyn",
                    pubkey=hit.get("pubkey"),
                    detail=hit,
                )
            )

    ranked.sort(key=lambda h: (h.priority, -(h.btc_at_stake or 0)))

    battery = {
        "ecdsa_analysis": analysis,
        "sequential_nonce_hits": sequential,
        "lattice_candidates": lattice,
        "aranyn_puzzle_hits": aranyn,
        "range_window_hits": range_hits,
        "weak_prng_note": "Run scan_weak_entropy_addresses.py on payout addresses with known timestamps",
    }
    return battery, ranked


# --- Report ------------------------------------------------------------------

def write_markdown(payload: dict) -> str:
    s = payload["summary"]
    lines = [
        "# BTCparser sweep signature cross-check",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "## Coverage",
        "",
        f"| Metric | Value |",
        f"|--------|------:|",
        f"| Sweep transactions processed | **{s['sweeps_processed']}** |",
        f"| Total signatures harvested | **{s['total_signatures']}** |",
        f"| Unique pubkeys | **{s['unique_pubkeys']}** |",
        f"| Sweep vin signatures | **{s['sweep_vin_sigs']}** |",
        f"| Downstream signatures | **{s.get('downstream_sigs', 0)}** |",
        f"| Parser2 flagged addresses | **{s.get('parser2_flagged', 0)}** |",
        f"| Parser3 flagged addresses | **{s.get('parser3_flagged', 0)}** |",
        f"| API mirrors used | **{len(payload.get('api_mirrors', []))}** |",
        f"| API requests (total) | **{payload.get('api_stats', {}).get('total_requests', 0)}** |",
        f"| API failovers | **{payload.get('api_stats', {}).get('total_failovers', 0)}** |",
        f"| Ranked hits | **{len(payload.get('ranked_hits', []))}** |",
        "",
        "## Method battery results",
        "",
    ]
    bat = payload.get("method_battery", {})
    ecdsa = bat.get("ecdsa_analysis", {})
    lines.append(f"- Nonce reuse groups: **{len(ecdsa.get('nonce_reuse', []))}**")
    lines.append(f"- Recovered keys: **{len(ecdsa.get('recovered_keys', []))}**")
    lines.append(f"- Block1 r hits: **{len(ecdsa.get('block1_r_hits', []))}**")
    lines.append(f"- Lattice candidates (≥{LATTICE_MIN_SIGS} sigs): **{len(bat.get('lattice_candidates', []))}**")
    lines.append(f"- Sequential nonce hints: **{len(bat.get('sequential_nonce_hits', []))}**")
    lines.append(f"- Aranyn/puzzle overlaps: **{len(bat.get('aranyn_puzzle_hits', []))}**")
    lines.append(f"- Range window pairings: **{len(bat.get('range_window_hits', []))}**")
    lines.append("")

    hits = payload.get("ranked_hits", [])
    if hits:
        lines.extend(["## Ranked hits", "", "| Pri | Severity | Method | BTC | Summary |", "|----:|----------|--------|----:|---------|"])
        for h in hits[:25]:
            lines.append(
                f"| {h['priority']} | {h['severity']} | {h['method']} | {h.get('btc_at_stake') or ''} | {h['summary'][:70]} |"
            )
        lines.append("")
    else:
        lines.extend(["## Ranked hits", "", "No critical/high hits in this run.", ""])

    lines.extend([
        "## Sweep seeds",
        "",
    ])
    for sw in payload.get("sweeps", [])[:20]:
        lines.append(
            f"- `{sw['txid'][:16]}…` block {sw.get('block')} — {sw['source']} ({sw['vin_count']} vin, "
            f"{sw['total_out_sats']/1e8:.2f} BTC out)"
        )
    lines.append("")
    lines.append("Machine-readable: `output/btcparser_sweep_signatures.json`")
    return "\n".join(lines) + "\n"


# --- Main --------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quick", action="store_true", help="Known consolidations only (6 txs, no parser2/3, no awakened spends)")
    ap.add_argument("--walk-depth", type=int, default=2, help="Downstream UTXO walk depth from payout addresses")
    ap.add_argument("--max-txs-per-addr", type=int, default=20)
    ap.add_argument("--parser2-blocks", type=int, default=0, help="Also scan N recent tip blocks for parser2")
    ap.add_argument("--parser3-window-at", type=int, default=130673, help="Run parser3 100-block window ending here")
    ap.add_argument("--skip-parser3", action="store_true")
    ap.add_argument("--skip-parser2", action="store_true", help="Skip parser2 per-block whale discovery")
    ap.add_argument("--skip-feed", action="store_true")
    ap.add_argument(
        "--api-mirrors",
        nargs="*",
        default=None,
        help="Esplora API bases (default: 5 public mirrors, sharded by resource id)",
    )
    ap.add_argument("--api-delay", type=float, default=0.03, help="Min delay between API calls per mirror")
    args = ap.parse_args()

    mirrors = tuple(args.api_mirrors) if args.api_mirrors else DEFAULT_BASES
    api = MultiEsplora(mirrors, min_delay=args.api_delay)
    print(f"Using {len(mirrors)} Esplora mirrors: {', '.join(m.replace('https://', '') for m in mirrors)}")

    feed_status: dict[str, bool] = {}
    feed_txids: list[str] = []
    if not args.skip_feed:
        for i, url in enumerate(BTCPARSER_FEEDS, 1):
            html = fetch_btcparser_feed(url)
            ok = bool(html and len(html) > 100)
            feed_status[url] = ok
            if ok and html:
                feed_txids.extend(parse_btcparser_feed(html, i))

    sweep_sources = load_known_consolidations()
    if not args.quick:
        sweep_sources += load_awakened_first_spends()
    sweeps = dedupe_sweeps(sweep_sources)
    for txid in feed_txids[:30]:
        sweeps.append(SweepTx(txid=txid, block=None, source="btcparser_feed", cluster_id=f"feed_{txid[:8]}"))

    parser2_flagged: list[dict] = []
    parser3_flagged: list[dict] = []

    if not args.quick and not args.skip_parser2:
        bh_cache: dict[int, str] = {}
        tx_cache: dict[int, list] = {}
        prev_cache: dict[str, dict] = {}
        heights = sorted({s.block for s in sweeps if s.block})
        if args.parser2_blocks > 0:
            tip = api.tip_height()
            heights.extend(range(tip - args.parser2_blocks + 1, tip + 1))
        heights = sorted(set(heights))
        print(f"Parser2 scan: {len(heights)} block heights…", flush=True)
        p2, parser2_flagged = discover_parser2_sweeps(api, heights, bh_cache, tx_cache, prev_cache)
        sweeps = dedupe_sweeps(sweeps + p2)
        if not args.skip_parser3:
            p3, parser3_flagged = discover_parser3_sweeps(
                api, args.parser3_window_at, bh_cache, tx_cache, prev_cache
            )
            sweeps = dedupe_sweeps(sweeps + p3)

    # Enrich all sweeps (metadata)
    tx_meta: dict[str, dict] = {}
    for s in sweeps:
        enrich_sweep(api, s, tx_meta)

    records, harvest_stats = harvest_all_sweeps(
        api,
        sweeps,
        walk_depth=args.walk_depth,
        max_txs_per_addr=args.max_txs_per_addr,
    )

    battery, ranked = run_method_battery(records, sweeps)

    summary = {
        **harvest_stats,
        "parser2_flagged": len(parser2_flagged),
        "parser3_flagged": len(parser3_flagged),
        "sweep_seed_count": len(sweeps),
        "feed_txids": len(feed_txids),
    }

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "btcparser_feed_status": feed_status,
        "api_mirrors": list(mirrors),
        "api_stats": api.stats_summary(),
        "summary": summary,
        "sweeps": [asdict(s) for s in sweeps],
        "parser2_flagged": parser2_flagged[:50],
        "parser3_flagged": parser3_flagged[:50],
        "method_battery": battery,
        "ranked_hits": [asdict(h) for h in ranked],
        "signatures_sample": [asdict(r) for r in records[:40]],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2))
    OUT_MD.write_text(write_markdown(payload))

    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    print(
        f"Sweeps: {len(sweeps)} | Sigs: {harvest_stats['total_signatures']} | "
        f"Pubkeys: {harvest_stats['unique_pubkeys']} | Hits: {len(ranked)}"
    )
    crit = [h for h in ranked if h.priority == 0]
    if crit:
        print(f"CRITICAL: {len(crit)} hits — see ranked_hits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
