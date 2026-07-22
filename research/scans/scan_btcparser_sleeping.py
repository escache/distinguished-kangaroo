#!/usr/bin/env python3
"""Cross-reference BTCparser sleeping addresses with our recovery graph.

BTCparser1 tracks ~64,529 *virgin* wallets (created 2009–2017, never sent an
outgoing tx, balance ≥ 10 BTC). This scan maps that universe onto our artifacts:

- early 50 BTC coinbase harvest (blocks 1–500)
- ECDSA signature / consolidation graph
- Aranyn Block 1 linear binding
- puzzle tier / TRAILING range windows
- trace_sender / btcorg cluster overlap

Live feed fetch from btcparser.com is attempted but optional; analysis runs on
local artifacts when the site is unreachable.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from kangaroo_solver.block1 import (
    ADDRESS_COMPRESSED,
    ADDRESS_UNCOMPRESSED,
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles

OUT_JSON = Path("output/btcparser_sleeping_crossref.json")
OUT_MD = Path("output/btcparser_sleeping_crossref.md")
EARLY_SCAN = Path("output/early_50btc_spent_scan.json")
SIG_HARVEST = Path("output/early_coinbase_sig_harvest.json")
RECOVERABLE = Path("output/recoverable_bitcoin_scan.json")
RANGE_SCAN = Path("output/range_applicability_scan.json")
CHAIN_MAP = Path("output/chain_relationship_map.json")
TRACE_CLUSTER = Path("output/trace_sender_cluster.json")
PUZZLE_CSV = Path("solver_data/puzzle_targets.csv")

BTCPARSER_FEEDS = (
    "https://btcparser.com/1/",
    "https://btcparser.com/2/",
    "https://btcparser.com/3/",
)

ADDR_RE = re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")
TX_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")

LOW71 = TRAILING_138 & ((1 << 71) - 1)
REST106 = TRAILING_138 & ((1 << 106) - 1)


@dataclass
class SleepingWallet:
    address: str | None
    pubkey: str | None
    block: int | None
    btc: float
    source: str
    virgin: bool = True
    spent: bool = False
    tags: list[str] = field(default_factory=list)


@dataclass
class Relationship:
    strength: str
    category: str
    summary: str
    wallets: list[str] = field(default_factory=list)
    recovery_method: str | None = None
    btc_at_stake: float | None = None
    detail: dict = field(default_factory=dict)


def _load_json(path: Path) -> dict | list | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def _fetch_text(url: str, timeout: float = 20.0) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "btcparser-crossref/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def parse_btcparser_feed(html: str, parser_id: int) -> list[dict]:
    """Best-effort parse of btcparser activity lines."""
    events: list[dict] = []
    for line in html.splitlines():
        line = line.strip()
        if not line or len(line) < 40:
            continue
        addrs = ADDR_RE.findall(line)
        txs = TX_RE.findall(line)
        if not addrs and not txs:
            continue
        events.append(
            {
                "parser": parser_id,
                "raw": line[:500],
                "addresses": addrs,
                "txids": txs,
            }
        )
    return events


def load_puzzle_index() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if PUZZLE_CSV.is_file():
        with PUZZLE_CSV.open(newline="") as f:
            for row in csv.DictReader(f):
                out[row["address"]] = {
                    "bits": int(row["bits"]),
                    "pubkey": row.get("pubkey", ""),
                    "solved": row.get("solved", "").lower() in ("1", "true", "yes"),
                }
    for p in load_puzzles():
        if p.address:
            out[p.address] = {
                "bits": p.number,
                "pubkey": p.public_key or "",
                "solved": p.solved,
            }
    return out


def build_sleeping_universe() -> list[SleepingWallet]:
    """Proxy BTCparser1 virgin wallets from our early-coinbase scan + anchors."""
    wallets: list[SleepingWallet] = []
    seen_pub: set[str] = set()
    seen_addr: set[str] = set()

    def add(
        *,
        address: str | None,
        pubkey: str | None,
        block: int | None,
        btc: float,
        source: str,
        virgin: bool = True,
        spent: bool = False,
        tags: list[str] | None = None,
    ) -> None:
        key = (pubkey or "").lower(), (address or "")
        if pubkey and pubkey.lower() in seen_pub:
            return
        if address and address in seen_addr and not pubkey:
            return
        if pubkey:
            seen_pub.add(pubkey.lower())
        if address:
            seen_addr.add(address)
        wallets.append(
            SleepingWallet(
                address=address,
                pubkey=pubkey,
                block=block,
                btc=btc,
                source=source,
                virgin=virgin,
                spent=spent,
                tags=tags or [],
            )
        )

    scan = _load_json(EARLY_SCAN) or {}
    for row in scan.get("unspent", []):
        add(
            address=row.get("p2pkh_address"),
            pubkey=row.get("pubkey_compressed"),
            block=row.get("block"),
            btc=row.get("value_btc", 50.0),
            source="early_unspent_coinbase",
            virgin=True,
            spent=False,
            tags=["btcparser1_candidate", "p2pk_coinbase"],
        )
    for row in scan.get("spent", []):
        add(
            address=row.get("p2pkh_address"),
            pubkey=row.get("pubkey_compressed"),
            block=row.get("block"),
            btc=row.get("value_btc", 50.0),
            source="early_spent_coinbase",
            virgin=False,
            spent=True,
            tags=["btcparser1_former", "awakened"],
        )

    # Explicit Aranyn / puzzle anchors (always in sleeping or high-value sets)
    add(
        address=ADDRESS_UNCOMPRESSED,
        pubkey=PUBLIC_KEY_COMPRESSED,
        block=1,
        btc=50.0,
        source="block1_aranyn",
        tags=["btcparser1_candidate", "aranyn_anchor", "p2pk_coinbase"],
    )
    add(
        address=ADDRESS_COMPRESSED,
        pubkey=PUBLIC_KEY_COMPRESSED,
        block=1,
        btc=0.0,
        source="block1_donation_p2pkh",
        tags=["donation_balance"],
    )

    rec = _load_json(RECOVERABLE) or {}
    for row in rec.get("puzzle_kangaroo", []):
        add(
            address=row.get("address"),
            pubkey=row.get("pubkey"),
            block=None,
            btc=row.get("btc", 0.0),
            source="puzzle_kangaroo",
            virgin=True,
            tags=["puzzle_challenge"],
        )

    return wallets


def pubkey_in_puzzle_range(pubkey: str, puzzle_n: int) -> bool:
    if not pubkey or len(pubkey) < 66:
        return False
    x = int(pubkey[2:], 16)
    p = get_puzzle(puzzle_n)
    if not p:
        return False
    return p.range_min <= x <= p.range_max


def find_relationships(wallets: list[SleepingWallet]) -> tuple[list[Relationship], dict]:
    relationships: list[Relationship] = []
    stats: dict = defaultdict(int)

    sig = _load_json(SIG_HARVEST) or {}
    rec = _load_json(RECOVERABLE) or {}
    rng = _load_json(RANGE_SCAN) or {}
    chain = _load_json(CHAIN_MAP) or {}
    trace = _load_json(TRACE_CLUSTER) or {}

    # --- Consolidation clusters (common key ownership) ----------------------------
    cons_by_block: dict[int, list[dict]] = defaultdict(list)
    for c in sig.get("consolidations", []) + rec.get("consolidations", []):
        for b in c.get("mined_blocks", []):
            cons_by_block[b].append(c)

    cluster_blocks: set[int] = set()
    for c in sig.get("consolidations", []):
        blocks = c.get("mined_blocks", [])
        if len(blocks) >= 2:
            cluster_blocks.update(blocks)
            relationships.append(
                Relationship(
                    strength="confirmed",
                    category="consolidation_cluster",
                    summary=(
                        f"Blocks {blocks} merged in tx {c['txid'][:16]}… "
                        f"(block {c.get('block')}) — shared spender"
                    ),
                    wallets=[f"block:{b}" for b in blocks],
                    recovery_method="ECDSA harvest on spend signatures (done; no weakness)",
                    btc_at_stake=len(blocks) * 50.0,
                    detail={"txid": c["txid"], "mined_blocks": blocks, "vin_count": c.get("vin_count")},
                )
            )

    # --- ECDSA weakness scan results ----------------------------------------------
    sig_stats = rec.get("signature_stats", sig.get("summary", {}))
    nonce_reuse = sig_stats.get("nonce_reuse", [])
    recovered = sig_stats.get("recovered_keys", [])
    if nonce_reuse or recovered:
        relationships.append(
            Relationship(
                strength="critical",
                category="ecdsa_exploit",
                summary=f"Nonce reuse / recovered keys: {len(recovered)}",
                recovery_method="Algebraic key recovery (instant)",
                detail={"nonce_reuse": nonce_reuse, "recovered_keys": recovered},
            )
        )
    else:
        relationships.append(
            Relationship(
                strength="confirmed",
                category="ecdsa_exploit",
                summary="No nonce reuse or recovered keys in harvested early-coinbase signatures",
                recovery_method=None,
                detail={"signatures": sig_stats.get("total_signatures", sig.get("summary", {}).get("total_signatures"))},
            )
        )
        stats["ecdsa_dead_end"] = 1

    # --- Aranyn linear binding on Block 1 -----------------------------------------
    block1_wallets = [w for w in wallets if w.block == 1 or "aranyn_anchor" in w.tags]
    if block1_wallets:
        relationships.append(
            Relationship(
                strength="confirmed",
                category="aranyn_binding",
                summary="Block 1 coinbase w ↔ signer d via off-chain ECDSA (one ECDLP)",
                wallets=[ADDRESS_UNCOMPRESSED, "signer:03fb92f3…"],
                recovery_method="Solve one scalar → other via w ≡ (z/s)+(r/s)·d; GPU kangaroo on trailing-66",
                btc_at_stake=50.0,
                detail={
                    "formula": "w ≡ (z/s) + (r/s)·d",
                    "block1_pubkey": PUBLIC_KEY_COMPRESSED,
                    "signer_pubkey": SIGNER_PUBLIC_KEY,
                    "trailing_138": hex(TRAILING_138),
                },
            )
        )

    # --- Puzzle / TRAILING range overlaps -----------------------------------------
    puzzle_hits: list[dict] = []
    for w in wallets:
        pub = w.pubkey
        if not pub:
            continue
        for n, label in ((71, "LOW71"), (105, "rest106"), (135, "TRAILING_138")):
            if pubkey_in_puzzle_range(pub, n):
                puzzle_hits.append({"block": w.block, "pubkey": pub, "puzzle": n, "window": label})
    if puzzle_hits:
        relationships.append(
            Relationship(
                strength="strong_hint",
                category="puzzle_range_overlap",
                summary=f"{len(puzzle_hits)} sleeping-wallet pubkeys fall in puzzle ranges",
                recovery_method="Bounded kangaroo if range center binds (see range_applicability_scan)",
                detail={"hits": puzzle_hits[:20]},
            )
        )
    else:
        relationships.append(
            Relationship(
                strength="confirmed",
                category="puzzle_range_overlap",
                summary="No early coinbase pubkey equals puzzle challenge pubkey or TRAILING×G",
                recovery_method="Apply TRAILING windows only to puzzle #71/#135 targets, not random coinbases",
                detail={"range_scan_summary": (rng or {}).get("summary", {})},
            )
        )

    # --- Puzzle kangaroo targets (bounded ECDLP) ------------------------------------
    for row in rec.get("puzzle_kangaroo", []):
        relationships.append(
            Relationship(
                strength="actionable",
                category="bounded_kangaroo",
                summary=f"Puzzle #{row['puzzle_bits']}: {row['btc']} BTC — {row.get('recoverable_via', 'kangaroo')}",
                wallets=[row.get("address", "")],
                recovery_method=row.get("recoverable_via", "Pollard kangaroo (GPU)"),
                btc_at_stake=row.get("btc"),
                detail={"pubkey": row.get("pubkey"), "work_bits": row.get("work_bits")},
            )
        )

    # --- Trace / relay cluster overlap --------------------------------------------
    cluster_addrs: set[str] = set(trace.get("cluster_addresses", [])) if trace else set()
    for e in (trace or {}).get("relay_chain", []):
        if e.get("from"):
            cluster_addrs.add(e["from"])
        if e.get("to"):
            cluster_addrs.add(e["to"])

    overlap = [w for w in wallets if w.address and w.address in cluster_addrs]
    if overlap:
        relationships.append(
            Relationship(
                strength="weak_hint",
                category="trace_cluster_overlap",
                summary=f"{len(overlap)} sleeping wallets touch trace_sender cluster",
                wallets=[w.address for w in overlap if w.address],
                detail={"note": "OP_RETURN [X] relay narrative; not a key leak"},
            )
        )

    # --- Chain graph entity links -------------------------------------------------
    if chain:
        entities = {e.get("id"): e for e in chain.get("entities", [])}
        rels = chain.get("relations", [])
        reuse = [r for r in rels if r.get("kind") == "pubkey_reuse"]
        if reuse:
            relationships.append(
                Relationship(
                    strength="pattern",
                    category="pubkey_reuse",
                    summary=f"{len(reuse)} early-chain pubkey reuse edges (wallet fingerprint)",
                    recovery_method=None,
                    detail={"sample": reuse[:5]},
                )
            )

    # --- Sleeping subset stats ----------------------------------------------------
    virgin_unspent = [w for w in wallets if w.virgin and not w.spent and w.btc >= 10]
    formerly_sleeping = [w for w in wallets if w.spent or "awakened" in w.tags]
    stats.update(
        {
            "virgin_unspent_wallets": len(virgin_unspent),
            "virgin_unspent_btc": sum(w.btc for w in virgin_unspent),
            "formerly_sleeping_count": len(formerly_sleeping),
            "consolidation_cluster_blocks": len(cluster_blocks),
            "puzzle_kangaroo_targets": len(rec.get("puzzle_kangaroo", [])),
        }
    )

    return relationships, dict(stats)


def rank_recovery_paths(relationships: list[Relationship]) -> list[dict]:
    """Priority order aligned with scan_recoverable_bitcoin.py."""
    ranked: list[dict] = []
    order = {
        "ecdsa_exploit": 0,
        "bounded_kangaroo": 1,
        "aranyn_binding": 2,
        "puzzle_range_overlap": 3,
        "consolidation_cluster": 4,
        "pubkey_reuse": 5,
        "trace_cluster_overlap": 6,
    }
    for r in sorted(relationships, key=lambda x: (order.get(x.category, 9), x.strength)):
        if r.recovery_method:
            ranked.append(
                {
                    "priority": order.get(r.category, 9),
                    "strength": r.strength,
                    "category": r.category,
                    "summary": r.summary,
                    "method": r.recovery_method,
                    "btc_at_stake": r.btc_at_stake,
                }
            )
    return ranked


def write_markdown(
    *,
    wallets: list[SleepingWallet],
    relationships: list[Relationship],
    stats: dict,
    feed_status: dict,
    ranked: list[dict],
) -> str:
    virgin = [w for w in wallets if w.virgin and not w.spent and w.btc >= 10]
    lines = [
        "# BTCparser sleeping addresses × our recovery graph",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## BTCparser1 universe (proxy)",
        "",
        "BTCparser1 tracks **64,529 virgin wallets** (2009–2017, never sent outgoing, ≥10 BTC).",
        "Live feed fetch:",
        "",
    ]
    for url, ok in feed_status.items():
        lines.append(f"- `{url}` — {'OK' if ok else 'unreachable'}")
    lines.extend(
        [
            "",
            "Local proxy (blocks 1–500 coinbases + anchors):",
            "",
            f"| Metric | Value |",
            f"|--------|------:|",
            f"| Virgin unspent (≥10 BTC) | **{stats.get('virgin_unspent_wallets', 0)}** (~{stats.get('virgin_unspent_btc', 0):.0f} BTC) |",
            f"| Formerly sleeping (awakened in our scan) | **{stats.get('formerly_sleeping_count', 0)}** |",
            f"| Consolidation-cluster blocks | **{stats.get('consolidation_cluster_blocks', 0)}** |",
            f"| Bounded puzzle kangaroo targets | **{stats.get('puzzle_kangaroo_targets', 0)}** |",
            "",
            "## Exploit / recovery relationships found",
            "",
        ]
    )

    by_cat: dict[str, list[Relationship]] = defaultdict(list)
    for r in relationships:
        by_cat[r.category].append(r)

    for cat in (
        "ecdsa_exploit",
        "bounded_kangaroo",
        "aranyn_binding",
        "puzzle_range_overlap",
        "consolidation_cluster",
        "pubkey_reuse",
        "trace_cluster_overlap",
    ):
        rows = by_cat.get(cat, [])
        if not rows:
            continue
        lines.append(f"### {cat.replace('_', ' ').title()}")
        lines.append("")
        for r in rows:
            lines.append(f"- **{r.strength}**: {r.summary}")
            if r.recovery_method:
                lines.append(f"  - Method: {r.recovery_method}")
            if r.btc_at_stake:
                lines.append(f"  - BTC at stake: {r.btc_at_stake}")
        lines.append("")

    lines.extend(
        [
            "## Recovery priority (our methods)",
            "",
            "| Pri | Category | Method | BTC |",
            "|----:|----------|--------|----:|",
        ]
    )
    for i, row in enumerate(ranked[:12], 1):
        btc = row.get("btc_at_stake") or ""
        lines.append(f"| {i} | {row['category']} | {row['method'][:60]} | {btc} |")

    lines.extend(
        [
            "",
            "## Verdict",
            "",
            "1. **Instant ECDSA exploits** — none in harvested signatures from awakened early coinbases.",
            "2. **Bounded kangaroo** — puzzle #135–#160 (+ #71 via LOW71 window) remain best public targets.",
            "3. **Block 1 sleeping coinbase** — virgin 50 BTC P2PK; Aranyn off-chain binding narrows search to trailing-66 GPU window, not chain sigs.",
            "4. **Consolidation clusters** — prove shared ownership among awakened miners; does **not** leak keys without ECDSA weakness.",
            "5. **471 unspent early coinbases** — btcparser1 subset; each needs full ~2^128 ECDLP unless range metadata binds (it does not for miner pubkeys).",
            "",
            "Machine-readable: `output/btcparser_sleeping_crossref.json`",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-fetch", action="store_true", help="Do not attempt btcparser.com fetch")
    args = ap.parse_args()

    feed_status: dict[str, bool] = {}
    feed_events: list[dict] = []
    if not args.skip_fetch:
        for i, url in enumerate(BTCPARSER_FEEDS, 1):
            html = _fetch_text(url)
            ok = bool(html and len(html) > 100)
            feed_status[url] = ok
            if ok and html:
                feed_events.extend(parse_btcparser_feed(html, i))
            time.sleep(0.2)

    wallets = build_sleeping_universe()
    relationships, stats = find_relationships(wallets)
    ranked = rank_recovery_paths(relationships)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "btcparser_feed_status": feed_status,
        "btcparser_feed_events": feed_events[:50],
        "btcparser1_proxy": {
            "description": "Virgin wallets from early_50btc_spent_scan unspent + Block1 anchor",
            "count": len([w for w in wallets if w.virgin and not w.spent]),
            "btcparser1_global_estimate": 64529,
        },
        "stats": stats,
        "sleeping_wallets_sample": [asdict(w) for w in wallets[:30]],
        "relationships": [asdict(r) for r in relationships],
        "recovery_priority": ranked,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2))
    OUT_MD.write_text(
        write_markdown(
            wallets=wallets,
            relationships=relationships,
            stats=stats,
            feed_status=feed_status,
            ranked=ranked,
        )
    )

    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    print(f"Virgin unspent proxy: {stats.get('virgin_unspent_wallets')} wallets, ~{stats.get('virgin_unspent_btc'):.0f} BTC")
    print(f"Relationships: {len(relationships)}; ranked recovery paths: {len(ranked)}")
    if not any(feed_status.values()):
        print("Note: btcparser.com feeds unreachable — used local artifact cross-reference only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
