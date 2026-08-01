#!/usr/bin/env python3
"""
Generate addresses from weak-entropy wallet methods and check on-chain usage.

Methods:
  - milksad: libbitcoin bx seed (MT19937 + 32-bit clock seed) → BIP39 → BIP44/49/84
  - milksad_raw: 32-byte PRNG output used directly as secp256k1 private key
  - phpcoinaddress: PHP mt_rand() private key loop → P2PKH

Uses mempool.space API (read-only). Does NOT attempt fund recovery.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from weak_entropy_cluster import cluster_candidates
from weak_entropy_prng import (
    iter_libbitcoin_seeds,
    libbitcoin_seed_from_nanoseconds,
    libbitcoin_v36_entropy,
    verify_milksad_test_vector,
)
from weak_entropy_wallet import (
    milksad_addresses,
    phpcoinaddress_p2pkh,
    raw_entropy_p2pkh,
)

API = "https://mempool.space/api"
OUT_JSON = Path("output/weak_entropy_address_scan.json")
OUT_MD = Path("output/weak_entropy_address_scan.md")

# Wall-clock ranges (nanoseconds) for high-activity weak-wallet periods
RANGES_NS = {
    "milksad_2018": (1514764800_000_000_000, 1546300800_000_000_000),  # 2018
    "milksad_2023_july": (1688169600_000_000_000, 1688774400_000_000_000),  # Jul 2023 week
    "randstorm_2012": (1325376000_000_000_000, 1356998400_000_000_000),  # 2012
}


@dataclass
class AddressHit:
    method: str
    seed_u32: int
    seed_ns: int | None
    address: str
    addr_type: str
    chain_stats: dict
    mempool_stats: dict
    tx_count: int
    funded_sat: int
    note: str = ""


@dataclass
class ScanReport:
    generated_at: str
    methods: list[str]
    seeds_checked: int
    addresses_checked: int
    hits: list[AddressHit] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    test_vector_ok: bool = False


def get_json(url: str, retries: int = 4) -> dict | list:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "weak-entropy-scan/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception as e:
            if i == retries - 1:
                raise
            time.sleep(1.5 * (i + 1))
    raise RuntimeError("unreachable")


def is_plausible_address(addr: str) -> bool:
    if addr.startswith("bc1") and 14 <= len(addr) <= 90:
        return True
    if addr.startswith("1") and 26 <= len(addr) <= 35:
        return True
    if addr.startswith("3") and 26 <= len(addr) <= 35:
        return True
    return False


def check_address(addr: str) -> tuple[dict, dict, int, int]:
    data = get_json(f"{API}/address/{addr}")
    chain = data.get("chain_stats", {})
    mem = data.get("mempool_stats", {})
    tx_count = chain.get("tx_count", 0) + mem.get("tx_count", 0)
    funded = chain.get("funded_txo_sum", 0) + mem.get("funded_txo_sum", 0)
    return chain, mem, tx_count, funded


def collect_milksad_candidates(seed_u32: int, seed_ns: int | None) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    addrs = milksad_addresses(seed_u32)
    for typ, addr in addrs.items():
        if typ == "mnemonic_prefix":
            continue
        out.append(("milksad", typ, addr))
    raw = libbitcoin_v36_entropy(seed_u32)
    out.append(("milksad_raw", "p2pkh", raw_entropy_p2pkh(raw)))
    return out


def collect_cluster_candidates(seed_u32: int) -> list[tuple[str, str, str]]:
    return [("milksad_cluster", f"offset_{off}", addr) for off, addr in cluster_candidates(seed_u32)]


def collect_phpcoinaddress_candidates(seed_u32: int) -> list[tuple[str, str, str]]:
    try:
        return [("phpcoinaddress", "p2pkh", phpcoinaddress_p2pkh(seed_u32))]
    except Exception:
        return []


def scan_seeds(
    seeds: list[tuple[int, int | None]],
    methods: set[str],
    delay: float,
) -> ScanReport:
    report = ScanReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        methods=sorted(methods),
        seeds_checked=len(seeds),
        addresses_checked=0,
        test_vector_ok=verify_milksad_test_vector(),
    )

    for seed_u32, seed_ns in seeds:
        candidates: list[tuple[str, str, str]] = []
        if "milksad" in methods or "milksad_raw" in methods:
            candidates.extend(collect_milksad_candidates(seed_u32, seed_ns))
        if "milksad_cluster" in methods:
            candidates.extend(collect_cluster_candidates(seed_u32))
        if "phpcoinaddress" in methods:
            candidates.extend(collect_phpcoinaddress_candidates(seed_u32))

        # filter by requested methods
        candidates = [c for c in candidates if c[0] in methods]

        for method, addr_type, addr in candidates:
            if not is_plausible_address(addr):
                continue
            report.addresses_checked += 1
            try:
                chain, mem, tx_count, funded = check_address(addr)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue
                report.errors.append(f"{addr}: HTTP {e.code}")
                continue
            except Exception as e:
                report.errors.append(f"{addr}: {e}")
                continue
            finally:
                if delay:
                    time.sleep(delay)

            if tx_count > 0 or funded > 0:
                note = ""
                if seed_u32 == 0:
                    note = "Milk Sad canonical test seed (entropy → famous mnemonic)"
                report.hits.append(
                    AddressHit(
                        method=method,
                        seed_u32=seed_u32,
                        seed_ns=seed_ns,
                        address=addr,
                        addr_type=addr_type,
                        chain_stats=chain,
                        mempool_stats=mem,
                        tx_count=tx_count,
                        funded_sat=funded,
                        note=note,
                    )
                )
    return report


def build_seed_list(args: argparse.Namespace) -> list[tuple[int, int | None]]:
    seen: set[int] = set()
    seeds: list[tuple[int, int | None]] = []

    def add(seed_u32: int, seed_ns: int | None) -> bool:
        if seed_u32 in seen:
            return len(seeds) >= args.limit
        seen.add(seed_u32)
        seeds.append((seed_u32, seed_ns))
        return len(seeds) >= args.limit

    if args.anchor_seeds:
        for s in (0, 1, 2, 0xFFFFFFFF):
            if add(s, None):
                return seeds

    if args.range_name:
        start_ns, end_ns = RANGES_NS[args.range_name]
        ns = start_ns
        while ns < end_ns:
            seed_u32 = libbitcoin_seed_from_nanoseconds(ns)
            if add(seed_u32, ns):
                return seeds
            ns += args.stride_ns
    elif args.seed_start is not None:
        for i in range(args.limit * 4):
            s = (args.seed_start + i * args.stride) & 0xFFFFFFFF
            if add(s, None):
                return seeds

    return seeds[: args.limit]


def render_md(report: ScanReport) -> str:
    lines = [
        "# Weak entropy address scan",
        "",
        f"Generated: {report.generated_at}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|------:|",
        f"| Milk Sad test vector | {'PASS' if report.test_vector_ok else 'FAIL'} |",
        f"| Methods | {', '.join(report.methods)} |",
        f"| Seeds checked | {report.seeds_checked} |",
        f"| Addresses checked | {report.addresses_checked} |",
        f"| On-chain hits | {len(report.hits)} |",
        "",
    ]
    if report.hits:
        lines.extend(["## Vulnerable / used addresses found", ""])
        for h in report.hits:
            btc = h.funded_sat / 1e8
            lines.append(f"### `{h.address}`")
            lines.append("")
            lines.append(f"- **Method:** {h.method} ({h.addr_type})")
            lines.append(f"- **Seed (u32):** `{h.seed_u32}`")
            if h.seed_ns is not None:
                dt = datetime.fromtimestamp(h.seed_ns / 1e9, tz=timezone.utc)
                lines.append(f"- **Wall time (approx):** {dt.isoformat()}")
            lines.append(f"- **Transactions:** {h.tx_count}")
            lines.append(f"- **Total received:** {btc:.8f} BTC ({h.funded_sat} sats)")
            if h.note:
                lines.append(f"- **Note:** {h.note}")
            lines.append("")
    else:
        lines.extend(["## Results", "", "No on-chain activity in sampled seed range.", ""])

    if report.errors:
        lines.extend(["## Errors", ""])
        for e in report.errors[:20]:
            lines.append(f"- {e}")
        lines.append("")

    lines.append(f"Machine-readable: `{OUT_JSON}`")
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description="Scan weak-entropy wallet addresses on-chain")
    p.add_argument("--methods", default="milksad,milksad_raw,milksad_cluster,phpcoinaddress")
    p.add_argument("--range-name", choices=list(RANGES_NS), default="milksad_2018")
    p.add_argument("--limit", type=int, default=500, help="Max seeds to check")
    p.add_argument("--stride-ns", type=int, default=86_400_000_000, help="Nanoseconds between samples (~86.4ms default)")
    p.add_argument("--seed-start", type=int, default=None)
    p.add_argument("--stride", type=int, default=1)
    p.add_argument("--anchor-seeds", action="store_true", help="Always include seeds 0,1,2,0xFFFFFFFF")
    p.add_argument("--delay", type=float, default=0.12, help="API delay seconds")
    p.add_argument("--quick", action="store_true", help="50 seeds, anchors only, milksad")
    args = p.parse_args()

    if args.quick:
        args.limit = 50
        args.anchor_seeds = True
        args.methods = "milksad,milksad_raw"
        args.stride_ns = 86_400_000_000_000 * 30

    methods = set(args.methods.split(","))
    seeds = build_seed_list(args)
    print(f"Scanning {len(seeds)} seeds, methods={methods}...")

    report = scan_seeds(seeds, methods, args.delay)

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(asdict(report), indent=2))
    OUT_MD.write_text(render_md(report))
    print(f"Done: {len(report.hits)} hits, {report.addresses_checked} addresses checked")
    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
