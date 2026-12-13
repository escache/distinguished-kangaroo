#!/usr/bin/env python3
"""
Enumerate keys from the weak-entropy PRNG families in `weak_entropy_families`
and look for on-chain usage.

Each family models how one piece of vulnerable wallet software turned
non-CSPRNG output into key material.  For a seed range the scanner derives the
candidate private keys, hashes every address form the software could have
published (P2PKH compressed/uncompressed, P2SH-P2WPKH, P2WPKH, and optionally
the BIP39/BIP44/49/84 tree), and matches them against a local hash160 index or
the mempool.space API.

Read-only: it reports which addresses exist on-chain, it does not spend.

Examples
--------
    python3 scan_weak_entropy_families.py --list
    python3 scan_weak_entropy_families.py --families php_mt_rand_legacy \\
        --seed-start 0 --count 200000 --index data/hash160.bin
    python3 scan_weak_entropy_families.py --families sha256_unix_seconds \\
        --time-range 2013-01-01 2013-01-08 --api
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mmap
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from build_loyce_index import decode_line
from kangaroo_solver.secp256k1 import N, scalar_mul
from weak_entropy_families import FAMILIES, family_keystream
from weak_entropy_wallet import (
    _bech32_encode,
    b58check,
    derive_path,
    entropy_to_mnemonic,
    mnemonic_to_seed,
    priv_to_pub_compressed,
    ripemd160,
)

API = "https://mempool.space/api"
OUT_JSON = Path("output/weak_entropy_families_scan.json")
OUT_MD = Path("output/weak_entropy_families_scan.md")

try:  # optional 50-200x speedup for the pubkey derivation
    from coincurve import PrivateKey as _PrivateKey
except ImportError:  # pragma: no cover - exercised only without coincurve
    _PrivateKey = None


@dataclass
class Hit:
    family: str
    seed: int
    address: str
    addr_type: str
    privkey_hex: str
    tx_count: int | None = None
    funded_sat: int | None = None


@dataclass
class Report:
    generated_at: str
    families: list[str]
    seeds_scanned: int
    candidates_checked: int
    matcher: str
    elapsed_s: float = 0.0
    hits: list[Hit] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Key → address forms
# ---------------------------------------------------------------------------


def _pubkeys(priv: bytes) -> tuple[bytes, bytes]:
    """(compressed, uncompressed) SEC pubkeys for a private key."""
    if _PrivateKey is not None:
        key = _PrivateKey(priv)
        return key.public_key.format(True), key.public_key.format(False)
    point = scalar_mul(int.from_bytes(priv, "big") % N)
    if point is None:
        raise ValueError("invalid private key")
    x, y = point
    prefix = 0x02 + (y & 1)
    return (
        bytes([prefix]) + x.to_bytes(32, "big"),
        b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big"),
    )


def hash160(data: bytes) -> bytes:
    return ripemd160(hashlib.sha256(data).digest())


def key_hash160s(priv: bytes) -> dict[str, bytes]:
    """hash160 for every address form a weak generator could have published."""
    compressed, uncompressed = _pubkeys(priv)
    h_c = hash160(compressed)
    redeem = bytes([0x00, 0x14]) + h_c
    return {
        "p2pkh": h_c,
        "p2pkh_uncompressed": hash160(uncompressed),
        "p2wpkh": h_c,
        "p2sh_p2wpkh": hash160(redeem),
    }


def address_for(addr_type: str, h160: bytes) -> str:
    if addr_type in ("p2pkh", "p2pkh_uncompressed"):
        return b58check(0x00, h160)
    if addr_type in ("p2sh_p2wpkh", "bip49_p2sh_p2wpkh"):
        return b58check(0x05, h160)
    if addr_type == "bip44_p2pkh":
        return b58check(0x00, h160)
    return _bech32_encode("bc", 0, h160)


BIP39_PATHS = (
    ("bip44", "m/44'/0'/0'/0/0"),
    ("bip49", "m/49'/0'/0'/0/0"),
    ("bip84", "m/84'/0'/0'/0/0"),
)


def bip39_hash160s(entropy: bytes) -> dict[str, bytes]:
    """Treat the weak bytes as BIP39 entropy (the Milk Sad shape)."""
    seed = mnemonic_to_seed(entropy_to_mnemonic(entropy))
    out: dict[str, bytes] = {}
    for label, path in BIP39_PATHS:
        priv = derive_path(seed, path)
        h_c = hash160(priv_to_pub_compressed(priv))
        if label == "bip49":
            out["bip49_p2sh_p2wpkh"] = hash160(bytes([0x00, 0x14]) + h_c)
        elif label == "bip84":
            out["bip84_p2wpkh"] = h_c
        else:
            out["bip44_p2pkh"] = h_c
    return out


def candidate_privkey(family_id: str, seed: int) -> bytes | None:
    raw = family_keystream(family_id, seed, 32)
    value = int.from_bytes(raw, "big")
    if value == 0 or value >= N:
        return None
    return raw


# ---------------------------------------------------------------------------
# Matchers
# ---------------------------------------------------------------------------


class Hash160Index:
    """Sorted packed 20-byte records, as produced by build_loyce_index.py.

    Memory-mapped so a full loyce.club dump can be matched without loading it.
    """

    RECORD = 20

    def __init__(self, path: Path) -> None:
        size = path.stat().st_size
        if size % self.RECORD:
            raise ValueError(f"{path} is not a packed hash160 index")
        self._file = path.open("rb")
        self._map = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
        self.count = size // self.RECORD

    def __len__(self) -> int:
        return self.count

    def __contains__(self, h160: bytes) -> bool:
        lo, hi = 0, self.count
        while lo < hi:
            mid = (lo + hi) // 2
            record = self._map[mid * self.RECORD : (mid + 1) * self.RECORD]
            if record < h160:
                lo = mid + 1
            else:
                hi = mid
        return lo < self.count and self._map[lo * self.RECORD : (lo + 1) * self.RECORD] == h160


class TargetSet:
    def __init__(self, path: Path) -> None:
        self.hashes = set()
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                self.hashes.add(decode_line(line))

    def __len__(self) -> int:
        return len(self.hashes)

    def __contains__(self, h160: bytes) -> bool:
        return h160 in self.hashes


class MempoolApi:
    """Live lookup; only sane for small candidate counts."""

    def __init__(self, delay: float = 0.12) -> None:
        self.delay = delay
        self.stats: dict[str, tuple[int, int]] = {}

    def used(self, address: str) -> tuple[int, int] | None:
        req = urllib.request.Request(
            f"{API}/address/{address}", headers={"User-Agent": "weak-entropy-families/1.0"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        finally:
            time.sleep(self.delay)
        chain = data.get("chain_stats", {})
        mem = data.get("mempool_stats", {})
        tx_count = chain.get("tx_count", 0) + mem.get("tx_count", 0)
        funded = chain.get("funded_txo_sum", 0) + mem.get("funded_txo_sum", 0)
        return (tx_count, funded) if tx_count or funded else None


# ---------------------------------------------------------------------------
# Seed sources
# ---------------------------------------------------------------------------


def parse_time(value: str) -> int:
    return int(datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def seed_iter(args: argparse.Namespace, family_id: str) -> Iterator[int]:
    if args.time_range:
        start, end = (parse_time(v) for v in args.time_range)
        if "millis" in family_id or family_id == "java_util_random":
            start, end = start * 1000, end * 1000
        step = args.stride
        seed = start
        while seed < end:
            yield seed
            seed += step
        return
    for i in range(args.count):
        yield args.seed_start + i * args.stride


# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------


def scan(args: argparse.Namespace) -> Report:
    families = args.families.split(",") if args.families else sorted(FAMILIES)
    for family_id in families:
        if family_id not in FAMILIES:
            raise SystemExit(f"unknown family: {family_id} (see --list)")

    matcher: Hash160Index | TargetSet | MempoolApi
    if args.index:
        matcher = Hash160Index(Path(args.index))
        matcher_name = f"index({args.index}, {len(matcher)} records)"
    elif args.targets:
        matcher = TargetSet(Path(args.targets))
        matcher_name = f"targets({args.targets}, {len(matcher)} records)"
    elif args.api:
        matcher = MempoolApi(args.delay)
        matcher_name = "mempool.space API"
    else:
        raise SystemExit("choose a matcher: --index, --targets or --api")

    report = Report(
        generated_at=datetime.now(timezone.utc).isoformat(),
        families=families,
        seeds_scanned=0,
        candidates_checked=0,
        matcher=matcher_name,
    )
    started = time.time()

    for family_id in families:
        for seed in seed_iter(args, family_id):
            report.seeds_scanned += 1
            try:
                priv = candidate_privkey(family_id, seed)
            except Exception as exc:  # keystream models can reject seeds
                report.errors.append(f"{family_id}/{seed}: {exc}")
                continue
            if priv is None:
                continue

            forms = key_hash160s(priv)
            if args.bip39:
                forms.update(bip39_hash160s(priv))

            for addr_type, h160 in forms.items():
                report.candidates_checked += 1
                if isinstance(matcher, MempoolApi):
                    if report.candidates_checked > args.api_max:
                        raise SystemExit(
                            f"--api refuses more than {args.api_max} lookups; "
                            "build a local index with build_loyce_index.py"
                        )
                    address = address_for(addr_type, h160)
                    try:
                        stats = matcher.used(address)
                    except Exception as exc:
                        report.errors.append(f"{address}: {exc}")
                        continue
                    if stats:
                        report.hits.append(
                            Hit(family_id, seed, address, addr_type, priv.hex(), *stats)
                        )
                elif h160 in matcher:
                    report.hits.append(
                        Hit(family_id, seed, address_for(addr_type, h160), addr_type, priv.hex())
                    )

    report.elapsed_s = round(time.time() - started, 3)
    return report


def render_md(report: Report) -> str:
    rate = report.candidates_checked / report.elapsed_s if report.elapsed_s else 0.0
    lines = [
        "# Weak-entropy family scan",
        "",
        f"Generated: {report.generated_at}",
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Families | {', '.join(report.families)} |",
        f"| Seeds scanned | {report.seeds_scanned} |",
        f"| Addresses checked | {report.candidates_checked} |",
        f"| Matcher | {report.matcher} |",
        f"| Elapsed | {report.elapsed_s}s ({rate:,.0f} addr/s) |",
        f"| Hits | {len(report.hits)} |",
        "",
    ]
    if report.hits:
        lines += ["## Hits", "", "| Family | Seed | Type | Address | Key |", "|---|---:|---|---|---|"]
        for hit in report.hits:
            lines.append(
                f"| {hit.family} | {hit.seed} | {hit.addr_type} | `{hit.address}` "
                f"| `{hit.privkey_hex[:16]}…` |"
            )
        lines.append("")
    else:
        lines += ["No on-chain match in the scanned seed range.", ""]
    if report.errors:
        lines += ["## Errors", ""] + [f"- {e}" for e in report.errors[:20]] + [""]
    lines.append(f"Machine-readable: `{OUT_JSON}`")
    return "\n".join(lines)


def print_families() -> None:
    width = max(len(f) for f in FAMILIES)
    print(f"{'family'.ljust(width)}  bits  verified against      name")
    for family in FAMILIES.values():
        verified = family.verified_against or "-"
        print(
            f"{family.id.ljust(width)}  {family.seed_bits:>4}  {verified:<21} {family.name}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="List known families and exit")
    parser.add_argument("--families", default="", help="Comma-separated family ids (default: all)")
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument("--count", type=int, default=10_000)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--time-range", nargs=2, metavar=("START", "END"), help="YYYY-MM-DD range for clock-seeded families")
    parser.add_argument("--index", help="Packed sorted hash160 index (build_loyce_index.py)")
    parser.add_argument("--targets", help="Text file of addresses/hash160 to match")
    parser.add_argument("--api", action="store_true", help="Check mempool.space (small runs only)")
    parser.add_argument("--api-max", type=int, default=500)
    parser.add_argument("--delay", type=float, default=0.12)
    parser.add_argument("--bip39", action="store_true", help="Also derive BIP39/44/49/84 addresses")
    parser.add_argument("--json", default=str(OUT_JSON))
    parser.add_argument("--md", default=str(OUT_MD))
    args = parser.parse_args()

    if args.list:
        print_families()
        return 0

    report = scan(args)
    out_json, out_md = Path(args.json), Path(args.md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(asdict(report), indent=2))
    out_md.write_text(render_md(report))
    print(
        f"{report.candidates_checked} addresses from {report.seeds_scanned} seeds "
        f"in {report.elapsed_s}s → {len(report.hits)} hits"
    )
    print(f"Wrote {out_json} and {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
