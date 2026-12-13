#!/usr/bin/env python3
"""Fan out the puzzle #135 sweep destination via MultiEsplora.

Starts at the #135 address, follows the July 2026 sweep into ``1Prestige…``,
then walks forward and backward tagging puzzle addresses from
``data/puzzle_targets.csv``.

Usage:
  PYTHONPATH=. python3 research/chain/fanout_puzzle135.py
  PYTHONPATH=. python3 research/chain/fanout_puzzle135.py --depth 4 --max-addr 40
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import deque
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.chain.multi_esplora import MultiEsplora  # noqa: E402

PUZZLE_CSV = ROOT / "data" / "puzzle_targets.csv"
OUT_JSON = ROOT / "output" / "fanout_puzzle135.json"
OUT_MD = ROOT / "output" / "fanout_puzzle135.md"

PUZZLE_135 = "16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v"
PRESTIGE = "1Prestige1zSYorBdz94KA2UbJW3hYLTn4"
SEED_TX = "817535430c600810080662dd425a2e335f771effd950d28fc443bce4a92fa812"


def load_puzzles() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not PUZZLE_CSV.exists():
        return out
    with open(PUZZLE_CSV, newline="") as f:
        for row in csv.DictReader(f):
            out[row["address"]] = {
                "bits": int(row["bits"]),
                "btc_value": float(row["btc_value"]),
                "solve_date": row.get("solve_date") or None,
                "key_known": bool(row.get("private_key")),
            }
    return out


def fmt_btc(sats: int) -> str:
    return f"{sats / 1e8:.8f}"


def when(tx: dict) -> str:
    ts = tx.get("status", {}).get("block_time")
    if not ts:
        return "unconfirmed"
    return datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%M UTC")


def address_stats(api: MultiEsplora, address: str) -> dict:
    info = api.get_json(f"/address/{address}", key=f"addrinfo:{address}")
    c = info["chain_stats"]
    return {
        "address": address,
        "tx_count": c["tx_count"],
        "funded_btc": c["funded_txo_sum"] / 1e8,
        "spent_btc": c["spent_txo_sum"] / 1e8,
        "balance_btc": (c["funded_txo_sum"] - c["spent_txo_sum"]) / 1e8,
        "funded_txo_count": c["funded_txo_count"],
        "spent_txo_count": c["spent_txo_count"],
    }


def summarize_tx(tx: dict, puzzles: dict[str, dict]) -> dict:
    vin = []
    for v in tx["vin"]:
        p = v.get("prevout") or {}
        addr = p.get("scriptpubkey_address")
        entry = {
            "address": addr,
            "value_btc": (p.get("value") or 0) / 1e8,
            "type": p.get("scriptpubkey_type"),
        }
        if addr in puzzles:
            entry["puzzle"] = puzzles[addr]["bits"]
        vin.append(entry)
    vout = []
    for i, o in enumerate(tx["vout"]):
        addr = o.get("scriptpubkey_address")
        entry = {
            "n": i,
            "address": addr,
            "value_btc": o["value"] / 1e8,
            "type": o.get("scriptpubkey_type"),
        }
        if addr in puzzles:
            entry["puzzle"] = puzzles[addr]["bits"]
        # OP_RETURN / null data
        if o.get("scriptpubkey_type") == "op_return" or addr is None:
            entry["asm"] = (o.get("scriptpubkey_asm") or "")[:160]
        vout.append(entry)
    return {
        "txid": tx["txid"],
        "block_height": tx.get("status", {}).get("block_height"),
        "when": when(tx),
        "fee_sats": tx.get("fee"),
        "vin": vin,
        "vout": vout,
        "puzzle_inputs": sorted(
            {e["puzzle"] for e in vin if "puzzle" in e}
        ),
        "puzzle_outputs": sorted(
            {e["puzzle"] for e in vout if "puzzle" in e}
        ),
    }


def neighbors(tx_summary: dict, address: str) -> set[str]:
    """Addresses one hop away from ``address`` in this tx."""
    addrs: set[str] = set()
    touches = any(v.get("address") == address for v in tx_summary["vin"]) or any(
        o.get("address") == address for o in tx_summary["vout"]
    )
    if not touches:
        return addrs
    for v in tx_summary["vin"]:
        if v.get("address") and v["address"] != address:
            addrs.add(v["address"])
    for o in tx_summary["vout"]:
        if o.get("address") and o["address"] != address:
            addrs.add(o["address"])
    return addrs


def bfs_fanout(
    api: MultiEsplora,
    seeds: list[str],
    puzzles: dict[str, dict],
    *,
    depth: int,
    max_addr: int,
    max_txs_per_addr: int,
) -> dict:
    tx_cache: dict[str, dict] = {}
    queue: deque[tuple[str, int, str | None]] = deque()
    for s in seeds:
        queue.append((s, 0, None))

    visited_addr: set[str] = set()
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    interesting_txs: dict[str, dict] = {}

    while queue and len(visited_addr) < max_addr:
        address, d, via = queue.popleft()
        if address in visited_addr:
            continue
        visited_addr.add(address)

        stats = address_stats(api, address)
        puzzle = puzzles.get(address)
        nodes[address] = {
            **stats,
            "depth": d,
            "via_txid": via,
            "puzzle": puzzle["bits"] if puzzle else None,
            "puzzle_meta": puzzle,
            "label": (
                f"puzzle #{puzzle['bits']}"
                if puzzle
                else ("1Prestige vanity" if address == PRESTIGE else None)
            ),
        }

        txs = api.address_txs(address, max_txs=max_txs_per_addr)
        for raw in txs:
            txid = raw["txid"]
            if txid not in interesting_txs:
                full = api.tx(txid, tx_cache)
                interesting_txs[txid] = summarize_tx(full, puzzles)
            summary = interesting_txs[txid]

            # Record edges for significant value moves involving this address.
            for o in summary["vout"]:
                if o.get("address") and any(
                    v.get("address") == address for v in summary["vin"]
                ):
                    edges.append(
                        {
                            "from": address,
                            "to": o["address"],
                            "txid": txid,
                            "value_btc": o["value_btc"],
                            "when": summary["when"],
                            "block_height": summary["block_height"],
                            "to_puzzle": o.get("puzzle"),
                            "from_puzzle": puzzles[address]["bits"]
                            if address in puzzles
                            else None,
                        }
                    )

            if d >= depth:
                continue
            for nxt in neighbors(summary, address):
                if nxt not in visited_addr:
                    queue.append((nxt, d + 1, txid))

    # Deduplicate edges by (from, to, txid)
    seen_e: set[tuple] = set()
    uniq_edges = []
    for e in edges:
        key = (e["from"], e["to"], e["txid"])
        if key in seen_e:
            continue
        seen_e.add(key)
        uniq_edges.append(e)

    return {
        "seeds": seeds,
        "seed_tx": SEED_TX,
        "depth": depth,
        "nodes": nodes,
        "edges": uniq_edges,
        "txs": interesting_txs,
        "api_stats": api.stats_summary(),
    }


def render_md(report: dict) -> str:
    lines = [
        "# Puzzle #135 fanout (Esplora)",
        "",
        f"Seed address: `{PUZZLE_135}`  ",
        f"Seed sweep tx: `{SEED_TX}`  ",
        f"Primary destination: `{PRESTIGE}`  ",
        f"BFS depth={report['depth']}, addresses visited={len(report['nodes'])}, "
        f"edges={len(report['edges'])}, txs={len(report['txs'])}.",
        "",
        "## Address nodes",
        "",
        "| Depth | Address | Label | Balance (BTC) | Funded | Spent | Txs |",
        "| ---: | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for addr, n in sorted(report["nodes"].items(), key=lambda kv: (kv[1]["depth"], -kv[1]["funded_btc"])):
        short = addr if len(addr) < 40 else addr[:20] + "…" + addr[-8:]
        lines.append(
            f"| {n['depth']} | `{short}` | {n.get('label') or '—'} | "
            f"{n['balance_btc']:.8f} | {n['funded_btc']:.8f} | "
            f"{n['spent_btc']:.8f} | {n['tx_count']} |"
        )

    lines += [
        "",
        "## Value edges (≥ 0.01 BTC)",
        "",
        "| When | From | To | BTC | Tx |",
        "| --- | --- | --- | ---: | --- |",
    ]
    big = [e for e in report["edges"] if e["value_btc"] >= 0.01]
    big.sort(key=lambda e: (e.get("block_height") or 0, e["txid"]))
    for e in big:
        frm = e["from"]
        to = e["to"]
        if e.get("from_puzzle"):
            frm = f"puzzle #{e['from_puzzle']}"
        elif frm == PRESTIGE:
            frm = "1Prestige"
        if e.get("to_puzzle"):
            to = f"puzzle #{e['to_puzzle']}"
        elif to == PRESTIGE:
            to = "1Prestige"
        lines.append(
            f"| {e['when']} | {frm} | {to} | {e['value_btc']:.8f} | "
            f"`{e['txid'][:16]}…` |"
        )

    # Highlight the seed sweep and puzzle-touching txs
    lines += ["", "## Notable transactions", ""]
    notable = []
    for txid, tx in report["txs"].items():
        if (
            txid == SEED_TX
            or tx["puzzle_inputs"]
            or tx["puzzle_outputs"]
            or any(v.get("address") == PRESTIGE for v in tx["vin"])
            or any(o.get("address") == PRESTIGE for o in tx["vout"])
        ):
            notable.append(tx)
    notable.sort(key=lambda t: (t.get("block_height") or 0))

    for tx in notable:
        lines.append(f"### `{tx['txid']}`")
        lines.append("")
        lines.append(
            f"Block {tx['block_height']} · {tx['when']} · fee {tx['fee_sats']} sats"
        )
        if tx["puzzle_inputs"] or tx["puzzle_outputs"]:
            lines.append(
                f"Puzzle tags: inputs={tx['puzzle_inputs'] or '—'} "
                f"outputs={tx['puzzle_outputs'] or '—'}"
            )
        lines.append("")
        lines.append("Inputs:")
        for v in tx["vin"]:
            tag = f" **puzzle #{v['puzzle']}**" if "puzzle" in v else ""
            lines.append(f"- `{v['address']}`{tag} — {v['value_btc']:.8f} BTC")
        lines.append("")
        lines.append("Outputs:")
        for o in tx["vout"]:
            tag = f" **puzzle #{o['puzzle']}**" if "puzzle" in o else ""
            addr = o.get("address") or f"nulldata ({o.get('asm', '')[:60]})"
            lines.append(f"- [{o['n']}] `{addr}`{tag} — {o['value_btc']:.8f} BTC")
        lines.append("")

    lines += [
        "## Esplora mirrors",
        "",
        "```json",
        json.dumps(report["api_stats"], indent=2),
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--depth", type=int, default=3, help="BFS hops from seeds")
    ap.add_argument("--max-addr", type=int, default=30, help="cap on visited addresses")
    ap.add_argument(
        "--max-txs-per-addr", type=int, default=25, help="tx page cap per address"
    )
    ap.add_argument(
        "--seed",
        action="append",
        default=None,
        help="extra seed address (default: #135 + 1Prestige)",
    )
    args = ap.parse_args(argv)

    puzzles = load_puzzles()
    seeds = args.seed or [PUZZLE_135, PRESTIGE]
    api = MultiEsplora(timeout=60.0, retries=4, min_delay=0.05)

    print(f"fanout seeds={seeds} depth={args.depth} max_addr={args.max_addr}")
    report = bfs_fanout(
        api,
        seeds,
        puzzles,
        depth=args.depth,
        max_addr=args.max_addr,
        max_txs_per_addr=args.max_txs_per_addr,
    )

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(render_md(report), encoding="utf-8")

    # Console summary
    print(f"wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"wrote {OUT_MD.relative_to(ROOT)}")
    print(f"nodes={len(report['nodes'])} edges={len(report['edges'])} txs={len(report['txs'])}")
    print("balances:")
    for addr, n in sorted(report["nodes"].items(), key=lambda kv: -kv[1]["balance_btc"]):
        if n["balance_btc"] > 0.0001 or n.get("puzzle") or addr == PRESTIGE:
            label = n.get("label") or ""
            print(f"  {n['balance_btc']:12.8f} BTC  {addr}  {label}")
    print("api:", json.dumps(report["api_stats"]["per_mirror"], indent=None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
