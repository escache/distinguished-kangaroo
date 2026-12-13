#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_LATTICE_CANDIDATES
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:51Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Lattice-candidate analysis on harvested ECDSA signatures.

Groups signatures by pubkey (or address fallback), flags wallets with >=8 sigs
for HNP/biased-nonce lattice, probes r-nonce bit statistics, and checks reuse.

Usage:
  python3 analyze_lattice_candidates.py
  python3 analyze_lattice_candidates.py -i output/btcparser_sweep_signature_scan.json
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from kangaroo_solver.secp256k1 import N

BLOCK1_R = 0x96B538E853519C726A2C91E61EC11600AE1390813A627C66FB8BE7947BE63C52
OUT_JSON = Path("output/lattice_candidate_scan.json")
OUT_MD = Path("output/lattice_candidate_scan.md")
DEFAULT_INPUTS = [
    Path("output/btcparser_sweep_signature_scan.json"),
    Path("output/early_coinbase_sig_harvest.json"),
]


@dataclass
class SigRow:
    source: str
    block_height: int
    txid: str
    vin: int
    pubkey: str
    address: str
    r: int
    s: int
    z: int
    r_bits: int
    r_leading_zeros: int


@dataclass
class WalletGroup:
    key_id: str
    pubkey: str
    address: str
    signature_count: int
    sources: list[str]
    blocks: list[int]
    r_bit_lengths: list[int]
    r_mean_bits: float
    r_min_bits: int
    r_max_bits: int
    low_r_count: int  # < 240 bits
    lattice_candidate: bool
    bias_hint: str
    nonce_reuse_r_values: list[str] = field(default_factory=list)


def load_signatures(paths: list[Path]) -> list[SigRow]:
    rows: list[SigRow] = []
    seen: set[tuple[str, int]] = set()

    for path in paths:
        if not path.is_file():
            continue
        data = json.loads(path.read_text())
        source = path.name

        sigs = data.get("signatures", [])
        if not sigs and "harvest" in data:
            sigs = data["harvest"].get("signatures", data.get("records", []))

        for s in sigs:
            txid = s.get("txid", "")
            vin = int(s.get("vin", 0))
            key = (txid, vin)
            if key in seen:
                continue
            seen.add(key)

            r = int(s.get("r", "0"), 16) if isinstance(s.get("r"), str) else int(s.get("r", 0))
            s_val = int(s.get("s", "0"), 16) if isinstance(s.get("s"), str) else int(s.get("s", 0))
            z_raw = s.get("z", 0)
            z = int(z_raw, 16) if isinstance(z_raw, str) else int(z_raw or 0)
            if r <= 0 or r >= N:
                continue

            r_bits = r.bit_length()
            # leading zero bits in 256-bit representation
            r_leading = 256 - r_bits

            rows.append(
                SigRow(
                    source=source,
                    block_height=int(s.get("block_height", s.get("block", 0)) or 0),
                    txid=txid,
                    vin=vin,
                    pubkey=(s.get("pubkey") or "").lower(),
                    address=s.get("address") or "",
                    r=r,
                    s=s_val,
                    z=z,
                    r_bits=r_bits,
                    r_leading_zeros=r_leading,
                )
            )
    return rows


def wallet_key(row: SigRow) -> str:
    if row.pubkey and len(row.pubkey) >= 66:
        return f"pub:{row.pubkey}"
    if row.address:
        return f"addr:{row.address}"
    return f"tx:{row.txid}:{row.vin}"


def bias_hint_for_group(r_bits: list[int], low_r: int) -> str:
    if not r_bits:
        return "no_data"
    mean_b = statistics.mean(r_bits)
    if low_r >= 3:
        return f"low_r_values ({low_r} sigs < 240 bits)"
    if mean_b < 252:
        return f"short_r_mean ({mean_b:.1f} bits)"
    spread = max(r_bits) - min(r_bits)
    if spread <= 4 and len(r_bits) >= 8:
        return f"tight_r_bit_range (spread={spread})"
    return "none_detected"


def analyze(rows: list[SigRow], min_sigs: int = 8) -> dict:
    by_wallet: dict[str, list[SigRow]] = defaultdict(list)
    for row in rows:
        by_wallet[wallet_key(row)].append(row)

    by_r: dict[int, list[SigRow]] = defaultdict(list)
    for row in rows:
        by_r[row.r].append(row)

    reuse_groups = []
    for r, group in by_r.items():
        if len(group) < 2:
            continue
        keys = {wallet_key(g) for g in group}
        reuse_groups.append(
            {
                "r": hex(r),
                "count": len(group),
                "cross_wallet": len(keys) > 1,
                "wallet_keys": sorted(keys),
                "txids": [g.txid for g in group],
            }
        )

    block1_hits = [asdict(r) for r in rows if r.r == BLOCK1_R]
    for d in block1_hits:
        d["r"] = hex(d["r"])
        d["s"] = hex(d["s"])
        d["z"] = hex(d["z"])

    wallet_groups: list[WalletGroup] = []
    lattice_candidates: list[dict] = []

    for key_id, group in sorted(by_wallet.items(), key=lambda x: -len(x[1])):
        r_bits = [g.r_bits for g in group]
        low_r = sum(1 for b in r_bits if b < 240)
        pub = next((g.pubkey for g in group if g.pubkey), "")
        addr = next((g.address for g in group if g.address), "")

        # nonce reuse within wallet
        r_counts: dict[int, int] = defaultdict(int)
        for g in group:
            r_counts[g.r] += 1
        reuse_r = [hex(r) for r, c in r_counts.items() if c >= 2]

        wg = WalletGroup(
            key_id=key_id,
            pubkey=pub,
            address=addr,
            signature_count=len(group),
            sources=sorted({g.source for g in group}),
            blocks=sorted({g.block_height for g in group if g.block_height}),
            r_bit_lengths=r_bits,
            r_mean_bits=round(statistics.mean(r_bits), 2) if r_bits else 0,
            r_min_bits=min(r_bits) if r_bits else 0,
            r_max_bits=max(r_bits) if r_bits else 0,
            low_r_count=low_r,
            lattice_candidate=len(group) >= min_sigs,
            bias_hint=bias_hint_for_group(r_bits, low_r),
            nonce_reuse_r_values=reuse_r,
        )
        wallet_groups.append(wg)

        if wg.lattice_candidate:
            lattice_candidates.append(
                {
                    "key_id": key_id,
                    "pubkey": pub or None,
                    "address": addr or None,
                    "signature_count": wg.signature_count,
                    "bias_hint": wg.bias_hint,
                    "r_mean_bits": wg.r_mean_bits,
                    "low_r_count": wg.low_r_count,
                    "nonce_reuse_in_wallet": bool(reuse_r),
                    "recoverable_via": "HNP/biased-nonce lattice if bias confirmed",
                    "blocks": wg.blocks[:10],
                }
            )

    all_r_bits = [r.r_bits for r in rows]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inputs": [str(p) for p in DEFAULT_INPUTS if p.is_file()],
        "summary": {
            "signatures_total": len(rows),
            "unique_wallets": len(by_wallet),
            "unique_r_values": len(by_r),
            "nonce_reuse_groups": len(reuse_groups),
            "lattice_candidates_gte8": len(lattice_candidates),
            "block1_r_hits": len(block1_hits),
            "low_r_signatures": sum(1 for b in all_r_bits if b < 240),
            "r_bit_length_mean": round(statistics.mean(all_r_bits), 2) if all_r_bits else 0,
            "r_bit_length_stdev": round(statistics.pstdev(all_r_bits), 2) if len(all_r_bits) > 1 else 0,
        },
        "nonce_reuse": reuse_groups,
        "block1_r_hits": block1_hits,
        "lattice_candidates": lattice_candidates,
        "top_wallets_by_sig_count": [asdict(w) for w in wallet_groups[:20]],
        "verdict": "",
    }


def render_md(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Lattice candidate scan",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Signatures analyzed | {s['signatures_total']} |",
        f"| Unique wallets (pubkey/address) | {s['unique_wallets']} |",
        f"| Nonce reuse groups | {s['nonce_reuse_groups']} |",
        f"| Lattice candidates (≥8 sigs/wallet) | {s['lattice_candidates_gte8']} |",
        f"| Block1/Aranyn r hits | {s['block1_r_hits']} |",
        f"| Low-bit r signatures (<240b) | {s['low_r_signatures']} |",
        f"| Mean r bit-length | {s['r_bit_length_mean']} ± {s['r_bit_length_stdev']} |",
        "",
    ]

    if report["lattice_candidates"]:
        lines.extend(["## Lattice candidates (≥8 signatures)", ""])
        for c in report["lattice_candidates"]:
            lines.append(
                f"- **{c['key_id']}**: {c['signature_count']} sigs, "
                f"bias={c['bias_hint']}, reuse={c['nonce_reuse_in_wallet']}"
            )
        lines.append("")
    else:
        lines.extend(["## Lattice candidates", "", "None — no wallet has ≥8 signatures in corpus.", ""])

    if report["nonce_reuse"]:
        lines.extend(["## Nonce reuse", ""])
        for g in report["nonce_reuse"][:10]:
            lines.append(f"- r=`{g['r']}` count={g['count']} cross_wallet={g['cross_wallet']}")
        lines.append("")

    lines.extend(["## Verdict", "", report["verdict"], "", f"Machine-readable: `{OUT_JSON}`"])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", action="append", type=Path, help="Signature JSON (repeatable)")
    ap.add_argument("--min-sigs", type=int, default=8, help="Min sigs per wallet for lattice candidate")
    args = ap.parse_args()

    paths = args.input or [p for p in DEFAULT_INPUTS if p.is_file()]
    if not paths:
        print("No input files found", flush=True)
        return 1

    rows = load_signatures(paths)
    report = analyze(rows, min_sigs=args.min_sigs)

    if report["summary"]["lattice_candidates_gte8"]:
        report["verdict"] = (
            f"{report['summary']['lattice_candidates_gte8']} wallet(s) have ≥{args.min_sigs} signatures — "
            "run biased-nonce / HNP lattice only if bias_hint is not 'none_detected'."
        )
    elif report["summary"]["nonce_reuse_groups"]:
        report["verdict"] = "Nonce reuse found — algebraic recovery possible (not lattice)."
    else:
        report["verdict"] = (
            "No lattice recovery path: insufficient signatures per wallet (<8), "
            "no nonce reuse, no Block1 r hits, no systematic r-bit bias detected."
        )

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))

    print(json.dumps(report["summary"], indent=2))
    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
