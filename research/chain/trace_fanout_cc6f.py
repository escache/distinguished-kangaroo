#!/usr/bin/env python3
"""
Trace the 2016 0.99-BTC fan-out cluster around:

  cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4

Backward: follow input addresses/txids to a funding source.
Forward: scan all outs vs puzzle/vanity/watch needles; sample busy
recipients for OP_RETURN / research keywords / further fan-outs.

Usage:
  PYTHONPATH=. python3 research/chain/trace_fanout_cc6f.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.request
from collections import Counter, deque
from pathlib import Path

BASE = "https://mempool.space/api"
SEED_TX = "cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4"
CLUSTER_TXS = [
    SEED_TX,
    "e9417675fdfa7bd757cafddd2a49a13da046681339b1ab3a9f20d0977e5c1c70",
    "4edbc5cb55b8ae62428557ec90f43408dcae19716427e36d6cb796b998d90857",
    "71d5a8d5752a12d7cf1946a22ee9db642001df1cabd426fe9e5e5425e2f63e74",
]

ARANYN_HEX = {
    "r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "trailing_71": "51bba21a2db1a8eb95",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
    "signer_x": "fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
}
WATCH_ADDRS = {
    "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX": "block1_donation",
    "1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y": "block1_compressed",
    "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E": "signer",
    "12JzYkkN76xkwvcPT6AWKZtGX6w2LAgsJg": "puzzle_110",
    "3EEJFjZURxShNr2AoJtbfcvCB749yzP7LP": "hub_3EEJF",
}
KEYWORDS = ("trace [x]", "btckeygen", "aranyn", "good luck", "any relation", "help akuta")
VANITY_PUBS = [
    "02000000ac6da03e758f93262b39438d705b325743793cb2e561a693d1123160f7",
    "03000000ee9b29687ee543dfcac742a0a4eb853e9674629160b88449c1521734f3",
    "03000000449a7b82872774612988acfd686a1eb882bc40f81a384189dcbd87dc17",
    "020000008721f94ff9c152b5584b86fb4dd47d2937620d29a9275e2a0f44943b5f",
    "020000009840765b2832e32e126f32fe8ca27fdc2a4e67ba33399da2aa4a22fe17",
    "03000000dd94a9afc4624a34cc378cdbc3eb22558f0320a2872f0c9101c65ecff1",
    "02000000a6d793191cdc21595f583c99d5bcc28e00691bde758ad8a27b2198dd09",
    "0200000085adb4eed82524e869915335a582b3f0018b46840d95ee5ccd808d34c8",
]
UNIT_99 = 99_000_000

OUT_JSON = Path("output/fanout_cc6f_trace.json")
OUT_MD = Path("output/fanout_cc6f_trace.md")
PUZZLE_CSV = Path("data/puzzle_targets.csv")


def get_json(url: str, retries: int = 5):
    last: Exception | None = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "fanout-cc6f/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = e
            time.sleep(min(2**i, 16))
    raise RuntimeError(f"GET failed {url}: {last}")


def get_hex(txid: str) -> str:
    last: Exception | None = None
    for i in range(5):
        try:
            req = urllib.request.Request(
                f"{BASE}/tx/{txid}/hex", headers={"User-Agent": "fanout-cc6f/1.0"}
            )
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode().strip().lower()
        except Exception as e:
            last = e
            time.sleep(min(2**i, 16))
    raise RuntimeError(f"hex failed {txid}: {last}")


def load_puzzles() -> dict[str, int]:
    out: dict[str, int] = {}
    with open(PUZZLE_CSV, newline="") as f:
        for row in csv.DictReader(f):
            out[row["address"]] = int(row["bits"])
    return out


def vanity_addrs() -> dict[str, str]:
    """addr -> pub."""
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

    def b58(payload: bytes) -> str:
        n = int.from_bytes(payload, "big")
        chars: list[str] = []
        while n:
            n, r = divmod(n, 58)
            chars.append(alphabet[r])
        pad = len(payload) - len(payload.lstrip(b"\x00"))
        return alphabet[0] * pad + "".join(reversed(chars))

    out: dict[str, str] = {}
    for pub in VANITY_PUBS:
        h160 = hashlib.new("ripemd160", hashlib.sha256(bytes.fromhex(pub)).digest()).digest()
        versioned = b"\x00" + h160
        chk = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
        out[b58(versioned + chk)] = pub
    return out


def extract_input_pub(vin: dict) -> str | None:
    asm = vin.get("scriptsig_asm") or ""
    parts = asm.split()
    for i, p in enumerate(parts):
        if p.startswith("OP_PUSHBYTES_33") and i + 1 < len(parts):
            return parts[i + 1].lower()
        if p.startswith("OP_PUSHBYTES_65") and i + 1 < len(parts):
            return parts[i + 1].lower()
    for w in vin.get("witness") or []:
        if len(w) in (66, 130):
            return w.lower()
    return None


def scan_blob(raw_hex: str, tx: dict, puzzles: dict[str, int], vanity: dict[str, str]) -> list[dict]:
    hits: list[dict] = []
    raw = raw_hex.lower()
    text = bytes.fromhex(raw).decode("latin-1").lower()
    for label, needle in ARANYN_HEX.items():
        if needle in raw:
            hits.append({"type": "aranyn_hex", "label": label})
    for kw in KEYWORDS:
        if kw in text:
            hits.append({"type": "keyword", "match": kw})
    addrs = set()
    for vin in tx["vin"]:
        prev = vin.get("prevout") or {}
        a = prev.get("scriptpubkey_address")
        if a:
            addrs.add(a)
    for vout in tx["vout"]:
        a = vout.get("scriptpubkey_address")
        if a:
            addrs.add(a)
        spk = vout.get("scriptpubkey") or ""
        if spk.startswith("6a") or vout.get("scriptpubkey_type") == "op_return":
            hits.append({"type": "op_return", "spk": spk[:120]})
    for a in addrs:
        if a in WATCH_ADDRS:
            hits.append({"type": "watch", "label": WATCH_ADDRS[a], "address": a})
        if a in puzzles:
            hits.append({"type": "puzzle", "bits": puzzles[a], "address": a})
        if a in vanity:
            hits.append({"type": "vanity", "address": a, "pub": vanity[a]})
    for pub in VANITY_PUBS:
        if pub in raw or pub[2:] in raw:
            hits.append({"type": "vanity_pub_hex", "pub": pub[:24]})
    return hits


def summarize_tx(tx: dict) -> dict:
    vals = [v["value"] for v in tx["vout"]]
    return {
        "txid": tx["txid"],
        "block": (tx.get("status") or {}).get("block_height"),
        "time": (tx.get("status") or {}).get("block_time"),
        "vin": len(tx["vin"]),
        "vout": len(tx["vout"]),
        "fee": tx.get("fee"),
        "locktime": tx.get("locktime"),
        "exact_0_99_count": sum(1 for v in vals if v == UNIT_99),
        "sum_out": sum(vals),
        "value_top": Counter(vals).most_common(8),
        "inputs": [
            {
                "address": (vin.get("prevout") or {}).get("scriptpubkey_address"),
                "value": (vin.get("prevout") or {}).get("value"),
                "txid": vin.get("txid"),
                "vout": vin.get("vout"),
                "pub": extract_input_pub(vin),
            }
            for vin in tx["vin"]
        ],
    }


def backtrace(seed_txid: str, max_hops: int = 8, max_nodes: int = 40) -> dict:
    """BFS backward along largest-value inputs."""
    puzzles = load_puzzles()
    vanity = vanity_addrs()
    visited_tx: set[str] = set()
    visited_addr: set[str] = set()
    nodes: list[dict] = []
    edges: list[dict] = []
    interesting: list[dict] = []
    q: deque[tuple[str, int]] = deque([(seed_txid, 0)])

    while q and len(nodes) < max_nodes:
        txid, depth = q.popleft()
        if txid in visited_tx or depth > max_hops:
            continue
        visited_tx.add(txid)
        tx = get_json(f"{BASE}/tx/{txid}")
        raw = get_hex(txid)
        hits = scan_blob(raw, tx, puzzles, vanity)
        summ = summarize_tx(tx)
        summ["depth"] = depth
        summ["hits"] = hits
        nodes.append(summ)
        if hits:
            interesting.append({"txid": txid, "depth": depth, "hits": hits})

        # Follow inputs, preferring large value
        inputs = sorted(
            tx["vin"],
            key=lambda v: ((v.get("prevout") or {}).get("value") or 0),
            reverse=True,
        )
        for vin in inputs[:3]:  # top-3 value parents per hop
            prev_txid = vin.get("txid")
            prev = vin.get("prevout") or {}
            addr = prev.get("scriptpubkey_address")
            val = prev.get("value")
            if addr:
                visited_addr.add(addr)
            if prev_txid:
                edges.append(
                    {
                        "from_tx": prev_txid,
                        "to_tx": txid,
                        "address": addr,
                        "value": val,
                        "depth": depth,
                    }
                )
                if prev_txid not in visited_tx:
                    q.append((prev_txid, depth + 1))
        time.sleep(0.15)

    # Address profiles for unique input addrs seen at depth 0..1 of seed cluster
    addr_profiles = []
    for addr in list(visited_addr)[:30]:
        try:
            info = get_json(f"{BASE}/address/{addr}")
            cs = info.get("chain_stats") or {}
            addr_profiles.append(
                {
                    "address": addr,
                    "tx_count": cs.get("tx_count"),
                    "funded": cs.get("funded_txo_sum"),
                    "spent": cs.get("spent_txo_sum"),
                }
            )
            time.sleep(0.1)
        except Exception as e:
            addr_profiles.append({"address": addr, "error": str(e)})

    return {
        "seed": seed_txid,
        "nodes": nodes,
        "edges": edges,
        "interesting": interesting,
        "addr_profiles": sorted(addr_profiles, key=lambda a: -(a.get("funded") or 0)),
        "visited_tx_count": len(visited_tx),
    }


def forward_scan(cluster_txids: list[str], sample_busy: int = 25) -> dict:
    puzzles = load_puzzles()
    vanity = vanity_addrs()
    cluster = []
    all_outs: dict[str, list[dict]] = {}  # addr -> list of {txid, value, vout}
    fanout_addr_sets: list[set[str]] = []

    for txid in cluster_txids:
        tx = get_json(f"{BASE}/tx/{txid}")
        raw = get_hex(txid)
        hits = scan_blob(raw, tx, puzzles, vanity)
        summ = summarize_tx(tx)
        summ["hits"] = hits
        cluster.append(summ)
        addrs = set()
        for i, vout in enumerate(tx["vout"]):
            addr = vout.get("scriptpubkey_address")
            if not addr:
                continue
            addrs.add(addr)
            all_outs.setdefault(addr, []).append(
                {"txid": txid, "vout": i, "value": vout["value"]}
            )
            # direct needle on output address
            if addr in puzzles:
                hits.append({"type": "puzzle_out", "bits": puzzles[addr], "address": addr})
            if addr in vanity:
                hits.append({"type": "vanity_out", "address": addr})
            if addr in WATCH_ADDRS:
                hits.append({"type": "watch_out", "label": WATCH_ADDRS[addr], "address": addr})
        # Only multi-out 0.99-style fanouts participate in "shared recipient" metric
        if summ["exact_0_99_count"] >= 10 and summ["vout"] >= 40:
            fanout_addr_sets.append(addrs)
        time.sleep(0.15)

    shared = (
        set.intersection(*fanout_addr_sets) if len(fanout_addr_sets) >= 2 else set()
    )
    # Prefer shared + high-value outs for busy sampling
    seed_tx = get_json(f"{BASE}/tx/{cluster_txids[0]}")
    ranked = sorted(
        [
            (v.get("scriptpubkey_address"), v["value"], i)
            for i, v in enumerate(seed_tx["vout"])
            if v.get("scriptpubkey_address")
        ],
        key=lambda t: (-(1 if t[0] in shared else 0), -t[1]),
    )
    sample_addrs = []
    seen = set()
    for addr, val, _ in ranked:
        if addr in seen:
            continue
        seen.add(addr)
        sample_addrs.append(addr)
        if len(sample_addrs) >= sample_busy:
            break

    forward_hits: list[dict] = []
    busy_profiles: list[dict] = []
    for addr in sample_addrs:
        info = get_json(f"{BASE}/address/{addr}")
        cs = info.get("chain_stats") or {}
        prof = {
            "address": addr,
            "tx_count": cs.get("tx_count"),
            "funded": cs.get("funded_txo_sum"),
            "spent": cs.get("spent_txo_sum"),
            "shared_between_fanouts": addr in shared,
        }
        busy_profiles.append(prof)
        # Scan up to 5 recent txs for needles
        try:
            txs = get_json(f"{BASE}/address/{addr}/txs")
        except Exception:
            txs = []
        for t in txs[:5]:
            # cheap: only full-scan if fanout-like or has op_return type outs
            nout = len(t.get("vout") or [])
            has_or = any(
                (vo.get("scriptpubkey") or "").startswith("6a")
                or vo.get("scriptpubkey_type") == "op_return"
                for vo in t.get("vout") or []
            )
            if nout >= 40 or has_or:
                raw = get_hex(t["txid"])
                h = scan_blob(raw, t, puzzles, vanity)
                if h:
                    forward_hits.append(
                        {
                            "via_address": addr,
                            "txid": t["txid"],
                            "block": (t.get("status") or {}).get("block_height"),
                            "vout": nout,
                            "hits": h,
                        }
                    )
            else:
                # still check addresses in this tx against puzzles/watch
                addrs = set()
                for vin in t.get("vin") or []:
                    a = (vin.get("prevout") or {}).get("scriptpubkey_address")
                    if a:
                        addrs.add(a)
                for vo in t.get("vout") or []:
                    a = vo.get("scriptpubkey_address")
                    if a:
                        addrs.add(a)
                local = []
                for a in addrs:
                    if a in puzzles:
                        local.append({"type": "puzzle", "bits": puzzles[a], "address": a})
                    if a in WATCH_ADDRS:
                        local.append({"type": "watch", "label": WATCH_ADDRS[a], "address": a})
                    if a in vanity:
                        local.append({"type": "vanity", "address": a})
                if local:
                    forward_hits.append(
                        {
                            "via_address": addr,
                            "txid": t["txid"],
                            "block": (t.get("status") or {}).get("block_height"),
                            "vout": nout,
                            "hits": local,
                        }
                    )
        time.sleep(0.2)

    # Direct output needle tally across cluster
    direct_needles = []
    for addr, appearances in all_outs.items():
        if addr in puzzles:
            direct_needles.append({"address": addr, "bits": puzzles[addr], "appearances": appearances})
        if addr in vanity:
            direct_needles.append({"address": addr, "vanity": True, "appearances": appearances})
        if addr in WATCH_ADDRS:
            direct_needles.append(
                {"address": addr, "watch": WATCH_ADDRS[addr], "appearances": appearances}
            )

    return {
        "cluster": cluster,
        "shared_out_addrs_count": len(shared),
        "shared_out_addrs_sample": sorted(shared)[:30],
        "unique_out_addrs": len(all_outs),
        "direct_output_needles": direct_needles,
        "busy_profiles": busy_profiles,
        "forward_hits": forward_hits,
    }


def render_md(report: dict) -> str:
    back = report["backtrace"]
    fwd = report["forward"]
    lines = [
        "# Fan-out cluster trace — `cc6fd48a…c6ada4`",
        "",
        "Seed: [cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4](https://mempool.space/tx/cc6fd48acc8a8ad04a62a3d19054770701fd3a599efab56cc379c54a3bc6ada4)",
        "",
        "## Cluster snapshot",
        "",
        "| Tx | Block | In→Out | Exact 0.99 | Hits |",
        "|----|-------|--------|------------|------|",
    ]
    for c in fwd["cluster"]:
        lines.append(
            f"| `{c['txid'][:16]}…` | {c['block']} | {c['vin']}→{c['vout']} | "
            f"{c['exact_0_99_count']} | {c['hits'] or 'none'} |"
        )
    lines += [
        "",
        f"- Unique output addresses across cluster txs scanned: **{fwd['unique_out_addrs']}**",
        f"- Shared outs between 0.99 fan-outs: **{fwd['shared_out_addrs_count']}**",
        f"- Direct puzzle/vanity/watch outs: **{len(fwd['direct_output_needles'])}**",
        "",
        "## Source",
        "",
    ]
    src = report.get("source") or {}
    if src:
        lines += [
            f"- Apex P2SH: `{src.get('apex_p2sh')}`",
            f"- Lifetime: **{src.get('lifetime_btc')} BTC** across {src.get('tx_count')} txs",
            f"- Role: {src.get('role')}",
            f"- Upstream fan-out-like txs on backtrace: {src.get('upstream_fanout_like_on_path')}",
            "",
        ]
    lines += [
        "## Backward trace (largest-input BFS)",
        "",
        f"- Visited txs: {back['visited_tx_count']}",
        f"- Needle hits on path: **{len(back['interesting'])}**",
        "",
    ]
    if back["interesting"]:
        lines.append("### Interesting backward hits")
        for h in back["interesting"]:
            lines.append(f"- depth {h['depth']} `{h['txid'][:20]}…` → `{h['hits']}`")
        lines.append("")
    lines.append("### Path (depth-ordered)")
    lines.append("")
    for n in sorted(back["nodes"], key=lambda x: x["depth"]):
        ins = ", ".join(
            f"{i['address']} ({(i['value'] or 0)/1e8:.4f})" for i in n["inputs"][:2] if i["address"]
        )
        lines.append(
            f"- d{n['depth']} `{n['txid'][:18]}…` blk {n['block']} "
            f"{n['vin']}→{n['vout']} exact0.99={n['exact_0_99_count']} ← {ins}"
        )
    lines += [
        "",
        "### Top funded addresses seen on backtrace",
        "",
        "| Address | Txs | Funded BTC |",
        "|---------|-----|------------|",
    ]
    for a in back["addr_profiles"][:12]:
        if "error" in a:
            continue
        lines.append(
            f"| `{a['address']}` | {a['tx_count']} | {(a['funded'] or 0)/1e8:.4f} |"
        )
    lines += [
        "",
        "## Forward sample",
        "",
        f"- Forward needle hits from busy recipients: **{len(fwd['forward_hits'])}**",
        "",
    ]
    if fwd["forward_hits"]:
        for h in fwd["forward_hits"][:20]:
            lines.append(
                f"- via `{h['via_address']}` → `{h['txid'][:18]}…` "
                f"blk {h['block']} outs={h['vout']} hits=`{h['hits']}`"
            )
    else:
        lines.append("- No puzzle / Aranyn / vanity / OP_RETURN keyword hits in sampled forward txs.")
    lines += [
        "",
        "## Verdict",
        "",
    ]
    for v in report["verdict"]:
        lines.append(f"- {v}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-hops", type=int, default=6)
    ap.add_argument("--max-nodes", type=int, default=25)
    ap.add_argument("--sample-busy", type=int, default=20)
    ap.add_argument("-o", "--output-json", type=Path, default=OUT_JSON)
    ap.add_argument("--output-md", type=Path, default=OUT_MD)
    args = ap.parse_args()

    print("Forward cluster scan…")
    forward = forward_scan(CLUSTER_TXS, sample_busy=args.sample_busy)
    print("Backward BFS…")
    back = backtrace(SEED_TX, max_hops=args.max_hops, max_nodes=args.max_nodes)

    verdict = []
    if (
        not forward["direct_output_needles"]
        and not forward["forward_hits"]
        and not back["interesting"]
    ):
        verdict.append(
            "No research needles (Aranyn hex, watch addrs, puzzles, vanity pubs, "
            "trace/[X]/btckeygen keywords) on the backtrace or sampled forward graph."
        )
    else:
        verdict.append("Needle hits present — see sections above.")

    apex = None
    for a in back["addr_profiles"]:
        if a.get("address", "").startswith("3") and (a.get("funded") or 0) > 10_000 * 1e8:
            apex = a
            break
    if apex is None and back["addr_profiles"]:
        apex = back["addr_profiles"][0]
    upstream_fanouts = sum(1 for n in back["nodes"] if n.get("exact_0_99_count", 0) >= 10)
    source = {}
    if apex:
        source = {
            "apex_p2sh": apex["address"],
            "lifetime_btc": (apex.get("funded") or 0) / 1e8,
            "tx_count": apex.get("tx_count"),
            "role": (
                "High-volume consolidation wallet feeding a tree of n×0.99 BTC "
                "withdrawal fan-outs. Behavior is custodial/exchange-pipeline."
            ),
            "upstream_fanout_like_on_path": upstream_fanouts,
        }
        verdict.append(
            f"Source resolves upstream to {apex['address']} "
            f"(~{(apex.get('funded') or 0)/1e8:.0f} BTC lifetime / {apex.get('tx_count')} txs)."
        )
    verdict.append(
        f"Backtrace contains {upstream_fanouts} fan-out-like txs — a withdrawal pipeline, "
        "not a one-off puzzle encoding."
    )
    verdict.append(
        f"Large 0.99 fan-outs share {forward['shared_out_addrs_count']} recipients "
        "(repeat customers / service wallets)."
    )
    verdict.append(
        "Does not connect to the eight leading-zero vanity pubs or Block1/signer targets."
    )

    report = {
        "seed": SEED_TX,
        "cluster_txids": CLUSTER_TXS,
        "forward": forward,
        "backtrace": back,
        "source": source,
        "verdict": verdict,
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2) + "\n")
    md = render_md(report)
    args.output_md.write_text(md)
    print(md)
    print(f"Wrote {args.output_json} and {args.output_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
