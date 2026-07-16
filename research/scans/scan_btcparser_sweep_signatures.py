#!/usr/bin/env python3
"""
Scan BTCparser2/3 whale blocks and early mega-sweep heights for ECDSA signatures.

Fetches live BTCparser feeds (HTML), selects blocks with >=200 BTC aggregate moves,
then harvests legacy signatures from mempool.space and checks nonce reuse / low-r.

Usage:
  python3 scan_btcparser_sweep_signatures.py --walk-depth 0 --parser2-blocks 50 --skip-parser3
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from kangaroo_solver.secp256k1 import N

BASE = "https://mempool.space/api"
PARSER2_URL = "https://btcparser.com/2/"
PARSER3_URL = "https://btcparser.com/3/"
OUT_JSON = Path("output/btcparser_sweep_signature_scan.json")
OUT_MD = Path("output/btcparser_sweep_signature_scan.md")
SWEEP_INPUT = Path("output/early_50btc_spent_scan.json")

BLOCK1_R = 0x96B538E853519C726A2C91E61EC11600AE1390813A627C66FB8BE7947BE63C52
ARANYN_R = BLOCK1_R
WHALE_BTC = 200.0

BLOCK_HDR_RE = re.compile(
    r"Block\s*=\s*(\d+);\s*Transactions\s*=\s*(\d+);\s*Records\s*=\s*(\d+);\s*Filtered\s*=\s*(\d+)"
)
WHALE_LINE_RE = re.compile(
    r"<a href='[^']*\?a=([^']+)'>([^<]+)</a>;([0-9.]+);([0-9.-]+);(\d+);(\d+);"
)


@dataclass
class ParserBlock:
    height: int
    filtered: int
    transactions: int
    source: str
    whales: list[dict]


@dataclass
class SigHit:
    block_height: int
    txid: str
    vin: int
    address: str
    pubkey: str
    r: str
    s: str
    z: str
    value_btc: float | None


def get_bytes(url: str, retries: int = 4) -> bytes:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "btcparser-sweep-scan/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(1.5 * (i + 1))
    raise RuntimeError("unreachable")


def get_json(url: str):
    return json.loads(get_bytes(url))


def parse_btcparser_feed(url: str, source: str, max_blocks: int) -> list[ParserBlock]:
    raw = get_bytes(url).decode("utf-8", errors="replace")
    raw = html.unescape(raw)
    blocks: list[ParserBlock] = []
    current: ParserBlock | None = None

    for line in raw.splitlines():
        m = BLOCK_HDR_RE.search(line)
        if m:
            if current is not None:
                blocks.append(current)
                if len(blocks) >= max_blocks:
                    break
            height, tx_count, records, filtered = map(int, m.groups())
            current = ParserBlock(
                height=height,
                filtered=filtered,
                transactions=tx_count,
                source=source,
                whales=[],
            )
            continue
        if current is None:
            continue
        for wm in WHALE_LINE_RE.finditer(line):
            addr = wm.group(2)
            recv = float(wm.group(3))
            sent = float(wm.group(4))
            turnover = max(abs(recv), abs(sent), recv + abs(sent))
            if turnover >= WHALE_BTC:
                current.whales.append(
                    {
                        "address": addr,
                        "received_btc": recv,
                        "sent_btc": sent,
                        "in_txs": int(wm.group(5)),
                        "out_txs": int(wm.group(6)),
                    }
                )

    if current is not None and len(blocks) < max_blocks:
        blocks.append(current)

    return blocks


def sweep_heights(path: Path) -> list[int]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text())
    heights: set[int] = set()
    for key in ("spent_enriched", "spent"):
        for entry in data.get(key, []):
            h = entry.get("spend_block_height")
            if h is not None:
                heights.add(int(h))
    return sorted(heights)


def parse_der_sig(scriptsig_hex: str) -> tuple[int, int, int] | None:
    try:
        data = bytes.fromhex(scriptsig_hex)
    except ValueError:
        return None
    if not data:
        return None
    i = 0
    if data[i] <= 0x4B:
        ln = data[i]
        i += 1
    elif data[i] == 0x4C:
        ln = data[i + 1]
        i += 2
    else:
        return None
    der = data[i : i + ln]
    if not der or der[0] != 0x30:
        return None
    sighash = der[-1]
    body = der[:-1]
    pos = 2
    if body[pos] != 0x02:
        return None
    pos += 1
    rlen = body[pos]
    pos += 1
    r = int.from_bytes(body[pos : pos + rlen], "big")
    pos += rlen
    if body[pos] != 0x02:
        return None
    pos += 1
    slen = body[pos]
    pos += 1
    s = int.from_bytes(body[pos : pos + slen], "big")
    return r, s, sighash


def pubkey_from_scriptsig(scriptsig_hex: str) -> str | None:
    try:
        data = bytes.fromhex(scriptsig_hex)
    except ValueError:
        return None
    i = 0
    while i < len(data):
        op = data[i]
        if op <= 0x4B:
            ln = op
            i += 1
        elif op == 0x4C:
            ln = data[i + 1]
            i += 2
        else:
            break
        i += ln
    if i >= len(data):
        return None
    op = data[i]
    if op <= 0x4B:
        ln = op
        i += 1
    elif op == 0x4C:
        ln = data[i + 1]
        i += 2
    else:
        return None
    pub = data[i : i + ln].hex()
    if pub.startswith("04") and len(pub) == 130:
        x = pub[2:66]
        y = int(pub[66:130], 16)
        return ("02" if y % 2 == 0 else "03") + x
    if len(pub) == 66:
        return pub
    return None


def block_hash(height: int, cache: dict[int, str]) -> str:
    if height not in cache:
        cache[height] = get_bytes(f"{BASE}/block-height/{height}").decode().strip()
    return cache[height]


def block_txs(height: int, cache: dict[int, str]) -> list[dict]:
    h = block_hash(height, cache)
    txs: list[dict] = []
    url = f"{BASE}/block/{h}/txs"
    while url:
        batch = get_json(url)
        if not batch:
            break
        txs.extend(batch)
        if len(batch) < 25:
            break
        url = f"{BASE}/block/{h}/txs/{batch[-1]['txid']}"
        time.sleep(0.08)
    return txs


def address_txs(address: str, depth: int) -> list[dict]:
    if depth <= 0:
        return []
    txs: list[dict] = []
    url = f"{BASE}/address/{address}/txs"
    limit = 25 * depth
    while url and len(txs) < limit:
        batch = get_json(url)
        if not batch:
            break
        txs.extend(batch)
        if len(batch) < 25:
            break
        url = f"{BASE}/address/{address}/txs/chain/{batch[-1]['txid']}"
        time.sleep(0.1)
    return txs[:limit]


def harvest_block_sigs(height: int, cache: dict[int, str], walk_depth: int) -> list[SigHit]:
    hits: list[SigHit] = []
    seen: set[tuple[str, int]] = set()
    try:
        txs = block_txs(height, cache)
    except Exception:
        return hits

    whale_addrs: set[str] = set()
    for tx in txs:
        for vo in tx.get("vout", []):
            val = vo.get("value", 0) / 1e8
            addr = vo.get("scriptpubkey_address")
            if addr and val >= WHALE_BTC:
                whale_addrs.add(addr)

    extra_txs: list[dict] = []
    for addr in sorted(whale_addrs):
        extra_txs.extend(address_txs(addr, walk_depth))

    for tx in txs + extra_txs:
        for vi, vin in enumerate(tx.get("vin", [])):
            if vin.get("is_coinbase"):
                continue
            ss = vin.get("scriptsig") or ""
            if not ss:
                continue
            parsed = parse_der_sig(ss)
            if not parsed:
                continue
            key = (tx["txid"], vi)
            if key in seen:
                continue
            seen.add(key)
            r, s, _ = parsed
            pub = pubkey_from_scriptsig(ss) or ""
            addr = ""
            try:
                prev = get_json(f"{BASE}/tx/{vin['txid']}")
                prev_vo = prev["vout"][vin["vout"]]
                addr = prev_vo.get("scriptpubkey_address") or ""
                val = prev_vo.get("value", 0) / 1e8
            except Exception:
                val = None
            hits.append(
                SigHit(
                    block_height=height,
                    txid=tx["txid"],
                    vin=vi,
                    address=addr,
                    pubkey=pub,
                    r=hex(r),
                    s=hex(s),
                    z="0x0",
                    value_btc=val,
                )
            )
        time.sleep(0.02)
    return hits


def analyze_sigs(sigs: list[SigHit]) -> dict:
    by_r: dict[str, list[SigHit]] = defaultdict(list)
    for sig in sigs:
        by_r[sig.r.lower()].append(sig)

    reuse = []
    for r, group in by_r.items():
        if len(group) < 2:
            continue
        pubs = {g.pubkey for g in group if g.pubkey}
        reuse.append(
            {
                "r": r,
                "count": len(group),
                "cross_wallet": len(pubs) > 1,
                "blocks": sorted({g.block_height for g in group}),
                "txids": [g.txid for g in group],
            }
        )

    block1_hits = [asdict(s) for s in sigs if int(s.r, 16) == BLOCK1_R]
    low_r = [asdict(s) for s in sigs if int(s.r, 16).bit_length() < 240]

    return {
        "total_signatures": len(sigs),
        "unique_r": len(by_r),
        "nonce_reuse_groups": len(reuse),
        "nonce_reuse": reuse,
        "block1_r_hits": block1_hits,
        "aranyn_r_hits": block1_hits,
        "low_bit_r_count": len(low_r),
        "low_bit_r_sample": low_r[:12],
    }


def render_md(report: dict) -> str:
    lines = [
        "# BTCparser sweep signature scan",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|------:|",
        f"| Parser2 blocks parsed | {report['parser2_blocks_parsed']} |",
        f"| Parser2 whale blocks (Filtered>0) | {report['parser2_whale_blocks']} |",
        f"| Parser3 blocks parsed | {report['parser3_blocks_parsed']} |",
        f"| Sweep heights from early-50btc scan | {report['sweep_heights_count']} |",
        f"| Unique block targets | {report['unique_block_targets']} |",
        f"| Signatures harvested | {report['analysis']['total_signatures']} |",
        f"| Nonce reuse groups | {report['analysis']['nonce_reuse_groups']} |",
        f"| Block1/Aranyn r hits | {len(report['analysis']['block1_r_hits'])} |",
        f"| Low-bit r signatures | {report['analysis']['low_bit_r_count']} |",
        "",
    ]

    if report["parser2_whale_samples"]:
        lines.extend(["## Parser2 whale blocks (sample)", ""])
        for b in report["parser2_whale_samples"][:10]:
            lines.append(
                f"- Block **{b['height']}**: Filtered={b['filtered']}, "
                f"{len(b['whales'])} whale address(es)"
            )
        lines.append("")

    if report["analysis"]["nonce_reuse"]:
        lines.extend(["## Nonce reuse", ""])
        for g in report["analysis"]["nonce_reuse"][:10]:
            lines.append(f"- r=`{g['r']}` count={g['count']} blocks={g['blocks']}")
        lines.append("")

    if report["errors"]:
        lines.extend(["## Errors", ""])
        for e in report["errors"][:20]:
            lines.append(f"- {e}")
        lines.append("")

    lines.append(f"Machine-readable: `{OUT_JSON}`")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parser2-blocks", type=int, default=50, help="Recent parser2 blocks to read from feed")
    ap.add_argument("--parser3-blocks", type=int, default=20, help="Recent parser3 blocks (if enabled)")
    ap.add_argument("--skip-parser3", action="store_true")
    ap.add_argument("--walk-depth", type=int, default=0, help="Extra address-tx pages per whale output (0=block only)")
    ap.add_argument("--sweep-input", type=Path, default=SWEEP_INPUT)
    ap.add_argument("--delay", type=float, default=0.1)
    ap.add_argument("--max-blocks", type=int, default=12, help="Max distinct block heights to signature-scan")
    args = ap.parse_args()

    errors: list[str] = []
    parser2_blocks: list[ParserBlock] = []
    parser3_blocks: list[ParserBlock] = []

    try:
        parser2_blocks = parse_btcparser_feed(PARSER2_URL, "parser2", args.parser2_blocks)
    except Exception as exc:
        errors.append(f"parser2 feed: {exc}")

    if not args.skip_parser3:
        try:
            parser3_blocks = parse_btcparser_feed(PARSER3_URL, "parser3", args.parser3_blocks)
        except Exception as exc:
            errors.append(f"parser3 feed: {exc}")

    sweep = sweep_heights(args.sweep_input)
    whale_parser2 = [b for b in parser2_blocks if b.filtered > 0 or b.whales]
    whale_parser3 = [b for b in parser3_blocks if b.filtered > 0 or b.whales]

    target_heights: list[int] = []
    seen_h: set[int] = set()

    def add_height(h: int) -> None:
        if h not in seen_h:
            seen_h.add(h)
            target_heights.append(h)

    for b in whale_parser2 + whale_parser3:
        add_height(b.height)
    for h in sweep:
        add_height(h)

    target_heights = target_heights[: args.max_blocks]

    cache: dict[int, str] = {}
    all_sigs: list[SigHit] = []
    for i, height in enumerate(target_heights):
        print(f"scan block {height} ({i+1}/{len(target_heights)})", flush=True)
        try:
            sigs = harvest_block_sigs(height, cache, args.walk_depth)
            all_sigs.extend(sigs)
            print(f"  -> {len(sigs)} signatures", flush=True)
        except Exception as exc:
            errors.append(f"block {height}: {exc}")
        time.sleep(args.delay)

    analysis = analyze_sigs(all_sigs)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "feeds": {
            "parser2_url": PARSER2_URL,
            "parser3_url": None if args.skip_parser3 else PARSER3_URL,
            "parser2_reachable": bool(parser2_blocks),
            "parser3_reachable": bool(parser3_blocks) if not args.skip_parser3 else None,
        },
        "parser2_blocks_parsed": len(parser2_blocks),
        "parser2_whale_blocks": len(whale_parser2),
        "parser3_blocks_parsed": len(parser3_blocks),
        "sweep_heights_count": len(sweep),
        "unique_block_targets": len(target_heights),
        "target_heights": target_heights,
        "parser2_whale_samples": [
            {
                "height": b.height,
                "filtered": b.filtered,
                "transactions": b.transactions,
                "whales": b.whales[:8],
            }
            for b in whale_parser2[:15]
        ],
        "signatures": [asdict(s) for s in all_sigs],
        "analysis": analysis,
        "errors": errors,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(f"Done: {analysis['total_signatures']} sigs, {analysis['nonce_reuse_groups']} reuse groups")
    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
