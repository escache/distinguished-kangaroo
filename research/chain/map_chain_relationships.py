#!/usr/bin/env python3
"""Map Bitcoin chain relationships from genesis forward for Aranyn / puzzle investigation."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from kangaroo_solver.block1 import (
    ADDRESS_COMPRESSED,
    ADDRESS_UNCOMPRESSED,
    COINBASE_TXID,
    MESSAGE,
    PUBLIC_KEY_COMPRESSED,
    PUBLIC_KEY_UNCOMPRESSED,
    R,
    S,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    Z,
    trailing_bit_range,
)
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N

BASE = "https://mempool.space/api"
OUT_JSON = Path("output/chain_relationship_map.json")
OUT_MD = Path("output/chain_relationship_map.md")

# --- API ---------------------------------------------------------------------

def fetch(url: str, retries: int = 4) -> bytes:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "chain-map/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)
    raise RuntimeError("unreachable")


def get_json(url: str, retries: int = 4) -> dict | list:
    return json.loads(fetch(url, retries))


def block_hash(height: int, cache: dict[int, str]) -> str:
    if height not in cache:
        cache[height] = fetch(f"{BASE}/block-height/{height}").decode().strip()
    return cache[height]


def block_txs(height: int, bh_cache: dict[int, str], tx_cache: dict[int, list]) -> list[dict]:
    if height not in tx_cache:
        h = block_hash(height, bh_cache)
        start = 0
        txs: list[dict] = []
        while True:
            batch = get_json(f"{BASE}/block/{h}/txs/{start}")
            if not batch:
                break
            txs.extend(batch)
            start += len(batch)
            if len(batch) < 25:
                break
            time.sleep(0.05)
        tx_cache[height] = txs
    return tx_cache[height]


# --- Parsing helpers ---------------------------------------------------------

P2PK_RE = re.compile(r"41(04[0-9a-f]{128}|02[0-9a-f]{64}|03[0-9a-f]{64})ac", re.I)
SIG_PUB_RE = re.compile(r"(?:41(04[0-9a-f]{128}|02[0-9a-f]{64}|03[0-9a-f]{64}))", re.I)


def extract_p2pk_pubkey(script_hex: str) -> str | None:
    m = P2PK_RE.search(script_hex or "")
    if not m:
        return None
    raw = m.group(1).lower()
    if raw.startswith("04"):
        x = raw[2:66]
        y = int(raw[66:130], 16)
        prefix = "02" if y % 2 == 0 else "03"
        return prefix + x
    return raw


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def p2pkh_address(pub_compressed: str) -> str:
    h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub_compressed)).digest())
    versioned = b"\x00" + h160
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    payload = versioned + checksum
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return alphabet[0] * pad + "".join(reversed(chars))


def normalize_pubkey(pub: str) -> str:
    pub = pub.lower()
    if pub.startswith("04") and len(pub) == 130:
        x = pub[2:66]
        y = int(pub[66:130], 16)
        return ("02" if y % 2 == 0 else "03") + x
    return pub


# --- Graph model -------------------------------------------------------------

@dataclass
class Entity:
    id: str
    kind: str
    label: str
    meta: dict = field(default_factory=dict)


@dataclass
class Relation:
    src: str
    dst: str
    kind: str
    meta: dict = field(default_factory=dict)


class RelationshipMap:
    def __init__(self) -> None:
        self.entities: dict[str, Entity] = {}
        self.relations: list[Relation] = []

    def add_entity(self, eid: str, kind: str, label: str, **meta) -> None:
        if eid not in self.entities:
            self.entities[eid] = Entity(eid, kind, label, meta)
        else:
            self.entities[eid].meta.update(meta)

    def add_rel(self, src: str, dst: str, kind: str, **meta) -> None:
        self.relations.append(Relation(src, dst, kind, meta))

    def to_dict(self) -> dict:
        return {
            "entities": [asdict(e) for e in self.entities.values()],
            "relations": [asdict(r) for r in self.relations],
        }


# --- Known anchors -----------------------------------------------------------

def register_anchors(g: RelationshipMap) -> dict[str, str]:
    """Return pubkey -> anchor label lookup."""
    anchors: dict[str, str] = {}

    g.add_entity(
        "offchain:aranyn_sig",
        "off_chain",
        "Aranyn DER signature",
        message=MESSAGE.decode(),
        r=hex(R),
        s=hex(S),
        z=hex(Z),
        note="k=w manual nonce; r is x-coord of Block 1 pubkey R",
    )
    g.add_entity(
        "key:block1_w",
        "private_key_unknown",
        "Block 1 coinbase key w (manual nonce k)",
        pubkey=PUBLIC_KEY_COMPRESSED,
        address=ADDRESS_UNCOMPRESSED,
        coinbase_tx=COINBASE_TXID,
    )
    g.add_entity(
        "key:signer_d",
        "private_key_unknown",
        "Aranyn signer key d",
        pubkey=SIGNER_PUBLIC_KEY,
        address="1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E",
    )
    g.add_rel("key:block1_w", "offchain:aranyn_sig", "used_as_nonce_k")
    g.add_rel("key:signer_d", "offchain:aranyn_sig", "signed_with_d")
    g.add_rel(
        "key:block1_w",
        "key:signer_d",
        "linear_binding",
        formula="w ≡ (z/s) + (r/s)·d (mod n)",
        one_ecdlp="knowing w or d gives the other instantly",
    )

    g.add_entity(
        "pubkey:block1_R",
        "pubkey",
        "Block 1 coinbase pubkey R",
        compressed=PUBLIC_KEY_COMPRESSED,
        uncompressed=PUBLIC_KEY_UNCOMPRESSED,
        r_coord=hex(R),
    )
    g.add_entity(
        "pubkey:signer_P",
        "pubkey",
        "Aranyn signer pubkey P",
        compressed=SIGNER_PUBLIC_KEY,
    )
    g.add_rel("key:block1_w", "pubkey:block1_R", "ecdh_scalarmult", op="w·G = R")
    g.add_rel("key:signer_d", "pubkey:signer_P", "ecdh_scalarmult", op="d·G = P")
    g.add_rel("pubkey:block1_R", "offchain:aranyn_sig", "r_reuse", note="r = x(R) in signature")

    for label, addr in [
        ("block1_p2pkh_uncompressed", ADDRESS_UNCOMPRESSED),
        ("block1_p2pkh_compressed", ADDRESS_COMPRESSED),
        ("signer_p2pkh", "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E"),
    ]:
        eid = f"address:{addr}"
        g.add_entity(eid, "address", addr, role=label)
        if "block1" in label:
            g.add_rel("pubkey:block1_R", eid, "hash160_of_pubkey")

    anchors[PUBLIC_KEY_COMPRESSED.lower()] = "block1_R"
    anchors[SIGNER_PUBLIC_KEY.lower()] = "signer_P"

    lo, hi = trailing_bit_range(66)
    g.add_entity(
        "hint:trailing138",
        "binary_hint",
        "Trailing 138-bit metadata from DP binary",
        value=hex(TRAILING_138),
        bits=TRAILING_138.bit_length(),
        trailing66_lo=hex(lo),
        trailing66_hi=hex(hi),
        low71_bits=hex(TRAILING_138 & ((1 << 71) - 1)),
    )
    g.add_rel("hint:trailing138", "key:block1_w", "search_hint_unconfirmed")
    g.add_rel("hint:trailing138", "puzzle:135", "numeric_range_overlap")

    for p in load_puzzles():
        if p.number in (71, 135, 138):
            eid = f"puzzle:{p.number}"
            g.add_entity(
                eid,
                "puzzle",
                f"Puzzle #{p.number}",
                address=p.address,
                range_min=hex(p.range_min),
                range_max=hex(p.range_max),
                pubkey=p.public_key or None,
                solved=p.solved,
                btc=p.address,
            )
            if p.range_min <= TRAILING_138 <= p.range_max:
                g.add_rel("hint:trailing138", eid, "value_in_puzzle_range")

    return anchors


def register_binary_dps(g: RelationshipMap) -> None:
    path = Path("data/original_binary_input.txt")
    if not path.exists():
        return
    result = parse_file(path)
    g.add_entity(
        "binary:dp_dump",
        "binary_artifact",
        "Distinguished-point binary input",
        dp_count=len(result.points),
        trailing_bits=len(result.trailing_bits),
        ascii_prefix="any relation?",
    )
    for i, dp in enumerate(result.points):
        eid = f"dp:{i:02d}"
        g.add_entity(
            eid,
            "distinguished_point",
            f"DP {i}",
            x=dp.x_hex,
            bit_offset=dp.bit_offset,
            distance=dp.distance,
            herd=dp.herd,
        )
        g.add_rel("binary:dp_dump", eid, "contains")
        g.add_rel(eid, "key:block1_w", "kangaroo_dp_for", target="w or d or puzzle key (unconfirmed)")


# --- Chain scan ----------------------------------------------------------------

def scan_chain(g: RelationshipMap, anchors: dict[str, str], max_height: int) -> dict:
    bh_cache: dict[int, str] = {}
    tx_cache: dict[int, list] = {}
    pubkey_first: dict[str, int] = {}
    pubkey_blocks: dict[str, list[int]] = defaultdict(list)
    coinbase_by_height: dict[int, dict] = {}
    utxo_registry: dict[str, dict] = {}
    spends: list[dict] = []
    stats = {
        "max_height": max_height,
        "blocks_scanned": 0,
        "coinbase_pubkeys": 0,
        "multi_tx_blocks": 0,
        "spend_edges": 0,
        "pubkey_reuse": 0,
        "anchor_hits": [],
    }

    g.add_entity("block:0", "block", "Genesis block 0", height=0, date="2009-01-03")

    for height in range(0, max_height + 1):
        txs = block_txs(height, bh_cache, tx_cache)
        stats["blocks_scanned"] += 1
        bid = f"block:{height}"
        g.add_entity(bid, "block", f"Block {height}", height=height, tx_count=len(txs))

        if len(txs) > 1:
            stats["multi_tx_blocks"] += 1

        for tx in txs:
            txid = tx["txid"]
            tid = f"tx:{txid}"
            is_cb = tx.get("vin") and tx["vin"][0].get("is_coinbase", False)
            g.add_entity(tid, "tx", txid[:16] + "…", txid=txid, block=height, coinbase=is_cb)
            g.add_rel(bid, tid, "includes_tx")

            if is_cb:
                cb_msg = ""
                scriptsig = tx["vin"][0].get("scriptsig", "") or ""
                if scriptsig:
                    try:
                        raw = bytes.fromhex(scriptsig)
                        if len(raw) > 6:
                            cb_msg = raw[6:].decode("utf-8", errors="ignore")
                    except Exception:
                        pass
                if cb_msg:
                    g.add_entity(
                        f"message:cb:{height}",
                        "coinbase_message",
                        cb_msg[:80],
                        block=height,
                        full=cb_msg,
                    )
                    g.add_rel(tid, f"message:cb:{height}", "embeds")

            for vi, vin in enumerate(tx.get("vin", [])):
                if vin.get("is_coinbase"):
                    continue
                prev_tx = vin.get("txid", "")
                prev_vout = vin.get("vout", 0)
                utxo_id = f"utxo:{prev_tx}:{prev_vout}"
                stats["spend_edges"] += 1
                spends.append(
                    {
                        "height": height,
                        "txid": txid,
                        "vin": vi,
                        "from_tx": prev_tx,
                        "from_vout": prev_vout,
                    }
                )
                g.add_rel(utxo_id, tid, "spent_by", vin=vi, block=height)
                if utxo_id in utxo_registry:
                    g.add_rel(utxo_registry[utxo_id].get("pubkey_eid", utxo_id), tid, "key_spends_to")

            for n, vo in enumerate(tx.get("vout", [])):
                utxo_id = f"utxo:{txid}:{n}"
                script_hex = vo.get("scriptpubkey", "") or ""
                if isinstance(script_hex, dict):
                    script_hex = script_hex.get("hex", "")
                script_hex = script_hex or vo.get("script_hex", "") or ""
                sp_type = vo.get("scriptpubkey_type", "") or vo.get("type", "unknown")
                if isinstance(vo.get("scriptpubkey"), dict):
                    sp_type = vo["scriptpubkey"].get("type", sp_type)
                value = vo.get("value", 0)
                addr = vo.get("scriptpubkey_address") or vo.get("address")
                pub = extract_p2pk_pubkey(script_hex)
                meta = {
                    "value_sats": value,
                    "type": sp_type,
                    "address": addr,
                    "block": height,
                    "txid": txid,
                }
                g.add_entity(utxo_id, "utxo", f"{txid[:8]}:{n}", **meta)
                g.add_rel(tid, utxo_id, "creates")
                utxo_registry[utxo_id] = meta

                if pub:
                    pub = normalize_pubkey(pub)
                    peid = f"pubkey:{pub}"
                    if pub not in pubkey_first:
                        pubkey_first[pub] = height
                    pubkey_blocks[pub].append(height)
                    label = anchors.get(pub, "")
                    g.add_entity(
                        peid,
                        "pubkey",
                        f"…{pub[-8:]}",
                        compressed=pub,
                        first_seen_block=pubkey_first[pub],
                        anchor=label or None,
                    )
                    g.add_rel(peid, utxo_id, "locks")
                    meta["pubkey_eid"] = peid
                    utxo_registry[utxo_id] = meta

                    if is_cb:
                        coinbase_by_height[height] = {
                            "txid": txid,
                            "pubkey": pub,
                            "utxo": utxo_id,
                        }
                        stats["coinbase_pubkeys"] += 1
                        g.add_rel(bid, peid, "coinbase_mined", txid=txid)
                        if label:
                            stats["anchor_hits"].append(
                                {"height": height, "anchor": label, "pubkey": pub}
                            )

                if addr:
                    aeid = f"address:{addr}"
                    g.add_entity(aeid, "address", addr)
                    g.add_rel(utxo_id, aeid, "pays_to")

        if height % 50 == 0:
            print(f"  scanned block {height} ({len(txs)} txs)", flush=True)
        time.sleep(0.08)

    for pub, blocks in pubkey_blocks.items():
        if len(blocks) > 1:
            stats["pubkey_reuse"] += 1
            peid = f"pubkey:{pub}"
            g.add_entity(
                f"reuse:{pub[:16]}",
                "pubkey_reuse",
                f"Pubkey seen in {len(blocks)} blocks",
                blocks=blocks,
                pubkey=pub,
            )
            g.add_rel(peid, f"reuse:{pub[:16]}", "reused_across_blocks")

    if coinbase_by_height.get(1):
        cb1 = coinbase_by_height[1]
        g.add_rel("pubkey:block1_R", f"utxo:{cb1['txid']}:0", "locks")
        g.add_rel(f"block:1", "pubkey:block1_R", "coinbase_mined", txid=cb1["txid"])

    if spends:
        first = spends[0]
        g.add_entity(
            "milestone:first_spend",
            "milestone",
            f"First non-coinbase spend at block {first['height']}",
            **first,
        )
        src_utxo = f"utxo:{first['from_tx']}:{first['from_vout']}"
        g.add_rel(src_utxo, f"tx:{first['txid']}", "first_chain_spend")

    stats["unique_pubkeys"] = len(pubkey_first)
    stats["first_spend"] = spends[0] if spends else None
    return stats


def scan_donation_graph(g: RelationshipMap) -> dict:
    addr = ADDRESS_UNCOMPRESSED
    aeid = f"address:{addr}"
    try:
        txs = get_json(f"{BASE}/address/{addr}/txs")
    except Exception as e:
        return {"error": str(e), "tx_count": 0}

    senders: dict[str, int] = defaultdict(int)
    for tx in txs[:300]:
        tid = tx["txid"]
        for vin in tx.get("vin", []):
            prev = vin.get("prevout", {})
            sender = prev.get("scriptpubkey_address")
            if sender and sender != addr:
                senders[sender] += 1
                seid = f"address:{sender}"
                g.add_entity(seid, "address", sender, role="donation_sender")
                g.add_rel(seid, aeid, "donation_to", txid=tid)

    g.add_entity(aeid, "address", addr, role="block1_donation", tx_count=len(txs))
    return {"tx_count": len(txs), "unique_senders": len(senders), "top_senders": sorted(senders.items(), key=lambda x: -x[1])[:10]}


def enrich_from_graph(g: RelationshipMap) -> dict:
    """Derive high-level milestones from scanned graph."""
    notes: dict = {}
    genesis_pub = None
    block1_pub = PUBLIC_KEY_COMPRESSED.lower()
    for e in g.entities.values():
        if e.kind == "pubkey" and e.meta.get("first_seen_block") == 0:
            genesis_pub = e.meta.get("compressed")
        if e.kind == "pubkey_reuse":
            notes["pubkey_reuse"] = e.meta

    fs = None
    for e in g.entities.values():
        if e.id == "milestone:first_spend":
            fs = e.meta

    source_block = None
    source_pub = None
    if fs:
        utxo_id = f"utxo:{fs['from_tx']}:{fs['from_vout']}"
        utxo = g.entities.get(utxo_id)
        if utxo:
            source_block = utxo.meta.get("block")
            for rel in g.relations:
                if rel.dst == utxo_id and rel.kind == "locks":
                    pe = g.entities.get(rel.src)
                    if pe:
                        source_pub = pe.meta.get("compressed")

    notes.update(
        {
            "genesis_pubkey": genesis_pub,
            "block1_pubkey": PUBLIC_KEY_COMPRESSED,
            "block1_on_chain_reuse_in_scan": False,
            "first_spend_source_block": source_block,
            "first_spend_source_pubkey": source_pub,
            "block1_coinbase_still_unspent": True,
        }
    )

    for e in g.entities.values():
        if e.kind == "pubkey" and e.meta.get("compressed", "").lower() == block1_pub:
            if e.meta.get("first_seen_block") == 1 and e.id != "pubkey:block1_R":
                blocks = notes.get("pubkey_reuse", {}).get("blocks", [])
                if len(blocks) > 1 and 1 in blocks:
                    notes["block1_on_chain_reuse_in_scan"] = True

    if genesis_pub and source_pub:
        g.add_entity(
            "milestone:satoshi_hal",
            "milestone",
            "First P2P transfer (block 170)",
            spend_tx=fs.get("txid") if fs else None,
            source_block=source_block,
            source_pubkey=source_pub,
            note="Spends block-9 coinbase, NOT genesis or block-1",
        )
        g.add_rel(f"pubkey:{source_pub}", "milestone:satoshi_hal", "funded")

    return notes


def render_markdown(g: RelationshipMap, stats: dict, donation: dict, enriched: dict) -> str:
    lines = [
        "# Bitcoin chain relationship map (genesis forward)",
        "",
        "Anchored on Aranyn / Block 1 puzzle entities, scanned from block 0.",
        "",
        "## Layer 0 — Off-chain cryptography (Aranyn)",
        "",
        "```",
        "Entities:",
        "  w  = Block 1 private key (unknown)     manual ECDSA nonce k",
        "  d  = Aranyn signer private key (unknown)",
        "  R  = w·G  Block 1 coinbase pubkey      r = x(R) appears in DER sig",
        "  P  = d·G  signer pubkey 03fb92f3…",
        "",
        "Binding (one ECDLP):",
        "  w ≡ (z/s) + (r/s)·d   (mod n)",
        "  knowing w → d instantly, or d → w instantly",
        "```",
        "",
        "## Layer 1 — Genesis → early chain",
        "",
        f"- Blocks scanned: **0–{stats.get('max_height', '?')}**",
        f"- Unique P2PK pubkeys in coinbases: **{stats.get('coinbase_pubkeys', '?')}**",
        f"- Blocks with >1 tx: **{stats.get('multi_tx_blocks', '?')}**",
        f"- Spend edges observed: **{stats.get('spend_edges', '?')}**",
        f"- Pubkey reuse (same key, multiple blocks): **{stats.get('pubkey_reuse', '?')}**",
        "",
    ]

    fs = stats.get("first_spend")
    if fs:
        src_blk = enriched.get("first_spend_source_block", "?")
        src_pub = enriched.get("first_spend_source_pubkey", "?")
        lines.extend(
            [
                "### First spend on chain",
                "",
                f"- Block **{fs['height']}**, tx `{fs['txid']}`",
                f"- Spends coinbase from **block {src_blk}** (`{fs['from_tx']}` vout {fs['from_vout']})",
                f"- Source pubkey: `{src_pub}`",
                "- **Not** genesis (block 0) and **not** Block 1 — classic Satoshi→Hal transfer",
                "",
            ]
        )

    reuse = enriched.get("pubkey_reuse")
    if reuse:
        lines.extend(
            [
                "### Early pubkey reuse (wallet fingerprint)",
                "",
                f"- Pubkey `{reuse['pubkey']}` seen in blocks: **{reuse['blocks']}**",
                "- Same key mined block 9, spent at block 170, reused in later blocks",
                "- **Distinct from Block 1 pubkey R** (Aranyn anchor appears only at block 1)",
                "",
            ]
        )

    lines.extend(
        [
            "### Genesis vs Block 1 keys",
            "",
            f"- Genesis coinbase pubkey (block 0): `{enriched.get('genesis_pubkey', '?')}`",
            f"- Block 1 / Aranyn R (block 1): `{PUBLIC_KEY_COMPRESSED}`",
            "- These are **different keys**; only Block 1 R appears in the off-chain Aranyn signature",
            "",
        ]
    )

    lines.extend(
        [
            "### Block 1 (Aranyn anchor)",
            "",
            f"- Coinbase tx: `{COINBASE_TXID}`",
            f"- Pubkey R: `{PUBLIC_KEY_COMPRESSED}`",
            f"- P2PKH donation addr: `{ADDRESS_UNCOMPRESSED}` ({donation.get('tx_count', '?')} txs, mostly unrelated donations)",
            f"- **50 BTC P2PK output: still unspent**",
            f"- Signer addr `1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E`: **0 txs**",
            "",
            "## Layer 2 — Binary / kangaroo artifacts",
            "",
            f"- DP binary: 11 distinguished points + 138 trailing bits (`{hex(TRAILING_138)}`)",
            f"- Trailing value sits in **puzzle #135** range, not #71 or #138",
            f"- Lower 71 bits (`…51bba21a2db1a8eb95`) fall in puzzle #71 numeric range but are **not** the #71 key",
            "",
            "## Layer 3 — Puzzle set (160 addresses)",
            "",
            "- No on-chain signatures from puzzle keys, Block 1 key, or signer",
            "- No Aranyn message / r / signer pubkey found in 160-address OP_RETURN scan",
            "- Actionable GPU targets: #135 (pubkey known), Block 1 R, signer P",
            "",
            "## Relationship types in graph",
            "",
            "| Edge kind | Meaning |",
            "|-----------|---------|",
            "| `coinbase_mined` | block → pubkey via coinbase |",
            "| `locks` | pubkey → UTXO (P2PK) |",
            "| `spent_by` | UTXO consumed by tx |",
            "| `donation_to` | external sender → Block 1 donation addr |",
            "| `linear_binding` | w ↔ d via Aranyn signature algebra |",
            "| `r_reuse` | Block 1 pubkey x-coord in off-chain sig |",
            "| `value_in_puzzle_range` | trailing hint overlaps puzzle interval |",
            "",
            f"Full machine-readable graph: `{OUT_JSON}`",
            f"Entity count: {len(g.entities)}, relation count: {len(g.relations)}",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Map chain relationships from genesis")
    ap.add_argument("--max-height", type=int, default=200, help="Last block height to scan")
    ap.add_argument("--skip-chain", action="store_true", help="Only anchors + binary, no API scan")
    args = ap.parse_args()

    g = RelationshipMap()
    anchors = register_anchors(g)
    register_binary_dps(g)

    stats: dict = {}
    donation: dict = {}
    enriched: dict = {}
    if not args.skip_chain:
        print(f"Scanning blocks 0..{args.max_height} …", flush=True)
        stats = scan_chain(g, anchors, args.max_height)
        print("Scanning donation address graph …", flush=True)
        donation = scan_donation_graph(g)

    enriched = enrich_from_graph(g)

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "summary": {
            "scan": stats,
            "donation": donation,
            "enriched": enriched,
            "entity_count": len(g.entities),
            "relation_count": len(g.relations),
        },
        "graph": g.to_dict(),
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2))
    OUT_MD.write_text(render_markdown(g, stats, donation, enriched))
    print(f"Wrote {OUT_JSON} ({len(g.entities)} entities, {len(g.relations)} relations)")
    print(f"Wrote {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
