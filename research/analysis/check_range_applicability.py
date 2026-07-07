#!/usr/bin/env python3
"""Check if TRAILING / puzzle / reduction range data applies to early coinbase addresses."""

from __future__ import annotations

import csv
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from kangaroo_solver.secp256k1 import G, N, scalar_mul

TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
REST106 = TRAILING_138 & ((1 << 106) - 1)
LOW71 = TRAILING_138 & ((1 << 71) - 1)
DIST32 = (TRAILING_138 >> 106) & ((1 << 32) - 1)
XOR_DIST = 0x55536FB
A_ZS = 0x663B49F1FEBEBA3D912A1DD7F9290A8C80E25D21D19E44808D9468F657FF823C
B_RS = 0xC93E215EB8B42BA42CB02A49166E0C49C7BD2AC202A30692B47E59FBD76F4A94

OUT_JSON = Path("output/range_applicability_scan.json")
OUT_MD = Path("output/range_applicability_scan.md")


@dataclass
class Target:
    label: str
    pubkey: str
    address: str | None
    btc: float | None
    source: str


def compress_point(x: int, y: int) -> str:
    return ("02" if y % 2 == 0 else "03") + format(x, "064x")


def pubkey_from_scalar(d: int) -> str | None:
    d %= N
    if d == 0:
        return None
    pt = scalar_mul(d, G)
    if pt is None:
        return None
    x, y = pt
    return compress_point(x, y)


def load_targets() -> list[Target]:
    targets: list[Target] = []
    seen: set[str] = set()

    def add(label, pub, addr, btc, source):
        if not pub or pub.lower() in seen:
            return
        seen.add(pub.lower())
        targets.append(Target(label, pub.lower(), addr, btc, source))

    scan = json.loads(Path("output/early_50btc_spent_scan.json").read_text())
    for e in scan.get("spent_enriched", scan.get("spent", [])):
        add(
            f"spent_coinbase_block_{e['block']}",
            e.get("pubkey_compressed"),
            e.get("p2pkh_address"),
            50.0,
            "early_50btc_spent",
        )
    for e in scan.get("unspent", [])[:50]:
        pub = e.get("pubkey_compressed")
        if pub:
            add(f"unspent_coinbase_block_{e.get('block')}", pub, e.get("p2pkh_address"), 50.0, "early_50btc_unspent")

    if Path("output/early_coinbase_sig_harvest.json").exists():
        har = json.loads(Path("output/early_coinbase_sig_harvest.json").read_text())
        for p in har.get("top_active_pubkeys", []):
            pk = p.get("pubkey", "")
            add(f"active_signer_{pk[:12]}", pk, None, None, "sig_harvest")

    if Path("output/recoverable_bitcoin_scan.json").exists():
        rec = json.loads(Path("output/recoverable_bitcoin_scan.json").read_text())
        for p in rec.get("puzzle_kangaroo", []):
            add(f"puzzle_{p['puzzle_bits']}", p["pubkey"], p["address"], p.get("btc"), "puzzle_challenge")

    csv_path = Path("data/puzzle_targets.csv")
    if not csv_path.exists():
        csv_path.parent.mkdir(exist_ok=True)
        subprocess.run(
            ["git", "show", "origin/cursor/chain-relationship-map-0faf:data/puzzle_targets.csv"],
            stdout=open(csv_path, "w"),
            check=False,
        )
    if csv_path.exists():
        with open(csv_path, newline="") as f:
            for row in csv.DictReader(f):
                if row.get("private_key", "").strip():
                    continue
                pk = row.get("public_key", "").strip()
                if pk:
                    add(f"puzzle_csv_{row['bits']}", pk, row["address"], float(row.get("btc_value") or 0), "puzzle_csv")

    return targets


def load_windows() -> list[dict]:
    windows = []
    red_path = Path("output/ecdlp_reduction_research.json")
    if not red_path.exists():
        subprocess.run(
            ["git", "show", "origin/cursor/ecdlp-reduction-research-0faf:output/ecdlp_reduction_research.json"],
            stdout=open(red_path, "w"),
            check=False,
        )
    if red_path.exists():
        data = json.loads(red_path.read_text())
        for w in data.get("top_windows", []):
            windows.append(
                {
                    "label": w["label"],
                    "lo": int(w["lo"], 16),
                    "hi": int(w["hi"], 16),
                    "bits": w.get("bits"),
                    "source": w.get("source"),
                    "puzzle135_overlap": w.get("puzzle135", {}).get("overlaps"),
                    "puzzle71_overlap": w.get("puzzle71", {}).get("overlaps"),
                }
            )
        t66 = data.get("trailing_66", {})
        if t66:
            windows.append(
                {
                    "label": "trailing_66",
                    "lo": int(t66["lo"], 16),
                    "hi": int(t66["hi"], 16),
                    "bits": 66,
                    "source": "TRAILING_138",
                    "puzzle135_overlap": True,
                    "puzzle71_overlap": False,
                }
            )

    # scalar candidates (point identity test)
    centers = {
        "TRAILING_138": TRAILING_138,
        "LOW71": LOW71,
        "REST106": REST106,
        "DIST32<<106": DIST32 << 106,
        "XOR_distances": XOR_DIST,
        "A_z/s": A_ZS,
        "B_r/s": B_RS,
    }
    for name, c in centers.items():
        windows.append({"label": f"point_test_{name}", "lo": c, "hi": c, "bits": 0, "source": name, "scalar_test": True})
    return windows


def puzzle_ranges() -> dict[int, tuple[int, int]]:
    out = {}
    csv_path = Path("data/puzzle_targets.csv")
    if not csv_path.exists():
        return out
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            b = int(row["bits"])
            out[b] = (int(row["range_min"], 16), int(row["range_max"], 16))
    return out


def scan() -> dict:
    targets = load_targets()
    windows = load_windows()
    puzzles = puzzle_ranges()

    # 1) Direct scalar → pubkey identity at range centers
    direct_hits = []
    for w in windows:
        if not w.get("scalar_test"):
            continue
        d = w["lo"] % N
        pub = pubkey_from_scalar(d)
        if not pub:
            continue
        for t in targets:
            if t.pubkey == pub:
                direct_hits.append(
                    {
                        "type": "scalar_center_equals_pubkey",
                        "center": w["label"],
                        "scalar": hex(d),
                        "target": t.label,
                        "pubkey": pub,
                        "address": t.address,
                        "btc": t.btc,
                    }
                )

    # 2) For each target pubkey, which windows could kangaroo apply (heuristic: no binding proof)
    kangaroo_candidates = []
    for t in targets:
        if t.source.startswith("puzzle"):
            continue  # puzzles have their own ranges
        for w in windows:
            if w.get("scalar_test"):
                continue
            bits = w.get("bits") or 0
            if bits > 80:
                continue
            kangaroo_candidates.append(
                {
                    "target": t.label,
                    "pubkey": t.pubkey,
                    "address": t.address,
                    "btc": t.btc,
                    "window": w["label"],
                    "window_bits": bits,
                    "lo": hex(w["lo"]),
                    "hi": hex(w["hi"]),
                    "kangaroo_work_bits": bits / 2,
                    "puzzle135_overlap": w.get("puzzle135_overlap"),
                    "puzzle71_overlap": w.get("puzzle71_overlap"),
                    "binding": "UNPROVEN — metadata not tied to this pubkey",
                }
            )

    # 3) Numeric: does scalar center fall in puzzle tier ranges?
    tier_hits = []
    for name, val in [
        ("TRAILING_138", TRAILING_138),
        ("LOW71", LOW71),
        ("REST106", REST106),
    ]:
        for tier, (lo, hi) in puzzles.items():
            if lo <= val <= hi:
                tier_hits.append({"value": name, "hex": hex(val), "puzzle_tier": tier, "in_range": True})

    # 4) Pubkey x-coordinate vs puzzle ranges (usually irrelevant but report)
    x_in_puzzle = []
    for t in targets:
        if len(t.pubkey) != 66:
            continue
        x = int(t.pubkey[2:], 16)
        for tier, (lo, hi) in puzzles.items():
            if tier in (71, 105, 135) and lo <= x <= hi:
                x_in_puzzle.append({"target": t.label, "x_in_puzzle": tier, "note": "x-coord in tier range (weak)"})

    # 5) Best actionable: puzzle targets where OUR windows overlap puzzle range
    puzzle_actionable = []
    for tier in (71, 105, 135):
        if tier not in puzzles:
            continue
        lo, hi = puzzles[tier]
        overlapping_windows = [
            w["label"]
            for w in windows
            if not w.get("scalar_test") and w["lo"] <= hi and w["hi"] >= lo
        ]
        tier_targets = [t for t in targets if f"puzzle_{tier}" in t.label or f"puzzle_csv_{tier}" in t.label]
        if tier_targets:
            for t in tier_targets:
                puzzle_actionable.append(
                    {
                        "puzzle": tier,
                        "address": t.address,
                        "pubkey": t.pubkey or "(unknown)",
                        "btc": t.btc,
                        "overlapping_windows": overlapping_windows[:10],
                        "applicable": len(overlapping_windows) > 0,
                    }
                )
        elif overlapping_windows:
            # tier range overlaps our windows even if pubkey missing in CSV
            puzzle_actionable.append(
                {
                    "puzzle": tier,
                    "address": f"(puzzle #{tier} range)",
                    "pubkey": "(no pubkey in CSV)",
                    "btc": None,
                    "overlapping_windows": overlapping_windows[:10],
                    "applicable": True,
                    "note": "LOW71/rest106/TRAILING windows overlap tier; need pubkey for kangaroo",
                }
            )

    # 6) Early coinbase pubkeys that ARE puzzle pubkeys
    puzzle_pubs = {t.pubkey for t in targets if "puzzle" in t.source}
    early_pubs = {t.pubkey: t for t in targets if "early_50btc" in t.source}
    cross = [
        {"pubkey": pk, **{k: getattr(early_pubs[pk], k) for k in ("label", "address", "btc")}}
        for pk in puzzle_pubs & set(early_pubs)
    ]

    return {
        "summary": {
            "targets_checked": len(targets),
            "windows_checked": len(windows),
            "direct_scalar_pubkey_hits": len(direct_hits),
            "early_coinbase_equals_puzzle_pubkey": len(cross),
            "puzzle_tier_numeric_hits": len(tier_hits),
            "unproven_kangaroo_pairings": len(kangaroo_candidates),
            "actionable_puzzle_overlaps": sum(1 for p in puzzle_actionable if p["applicable"]),
        },
        "direct_hits": direct_hits,
        "cross_early_puzzle_pubkey": cross,
        "tier_numeric_hits": tier_hits,
        "puzzle_actionable": puzzle_actionable,
        "x_coord_weak_hits": x_in_puzzle[:20],
        "kangaroo_candidates_sample": sorted(kangaroo_candidates, key=lambda x: x["window_bits"])[:30],
        "all_targets": [t.__dict__ for t in targets],
    }


def write_md(data: dict) -> None:
    s = data["summary"]
    lines = [
        "# Range data applicability scan",
        "",
        "Tests whether **TRAILING_138**, **LOW71**, **rest106**, and reduction windows apply to",
        "early 50 BTC coinbase addresses / active signers — **not** Aranyn-only.",
        "",
        "## Summary",
        "",
        f"| Check | Result |",
        f"|-------|--------:|",
        f"| Targets (pubkeys/addresses) | {s['targets_checked']} |",
        f"| Direct hit: range center scalar × G = target pubkey | **{s['direct_scalar_pubkey_hits']}** |",
        f"| Early coinbase pubkey = puzzle challenge pubkey | **{s['early_coinbase_equals_puzzle_pubkey']}** |",
        f"| TRAILING/LOW71 falls in puzzle #71/#135 key range | {s['puzzle_tier_numeric_hits']} tier hits |",
        f"| Unproven kangaroo pairings (early addr × our window) | {s['unproven_kangaroo_pairings']} |",
        "",
    ]

    if data["direct_hits"]:
        lines += ["## Direct scalar hits", ""]
        for h in data["direct_hits"]:
            lines.append(f"- **{h['center']}** → `{h['target']}` ({h['btc']} BTC)")
    else:
        lines += [
            "## Direct scalar hits",
            "",
            "**None.** No early coinbase pubkey equals `TRAILING×G`, `LOW71×G`, or other range centers.",
            "",
        ]

    if data["cross_early_puzzle_pubkey"]:
        lines += ["## Early coinbase = puzzle pubkey", ""]
        for c in data["cross_early_puzzle_pubkey"]:
            lines.append(f"- `{c['label']}`")
    else:
        lines += ["## Early coinbase = puzzle pubkey", "", "**None.**", ""]

    lines += ["## Puzzle targets where our windows overlap", ""]
    for p in data["puzzle_actionable"]:
        status = "✅ applicable" if p["applicable"] else "❌"
        lines.append(f"- **#{p['puzzle']}** `{p['address']}` ({p['btc']} BTC) — {status}")
        if p["overlapping_windows"]:
            lines.append(f"  - Windows: {', '.join(p['overlapping_windows'][:5])}")

    lines += [
        "",
        "## Early coinbase addresses + our range data",
        "",
        "**Not applicable without extra binding.**",
        "",
        "Our range metadata (TRAILING_138 ± N bits, LOW71, rest106) was derived from the",
        "Aranyn DP binary / Block 1 puzzle — not from these miner pubkeys.",
        "",
        "- **471 unspent** early 50 BTC coinbases: full ~2^128 ECDLP each",
        "- **29 spent** coinbase keys: no ECDSA weakness; range centers don't map to their pubkeys",
        "- Running TRAILING-centered kangaroo on e.g. block 9 `0311db93…` would be **unfounded**",
        "",
        "## What *is* applicable",
        "",
        "1. **Puzzle #135** (`16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v`) — TRAILING_138 ∈ #135 range; GPU kangaroo ~2^67",
        "2. **Puzzle #71** (`1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU`) — LOW71 window overlaps #71 key range (~2^35 kangaroo if center holds)",
        "3. **Puzzle #105** — rest106 ∈ #105 range (already solved)",
        "4. **Reduction windows** in `output/ecdlp_reduction_research.json` — use on puzzle pubkeys, not random coinbases",
        "",
    ]
    OUT_MD.write_text("\n".join(lines))


def main() -> None:
    data = scan()
    OUT_JSON.write_text(json.dumps(data, indent=2))
    write_md(data)
    print(json.dumps(data["summary"], indent=2))


if __name__ == "__main__":
    main()
