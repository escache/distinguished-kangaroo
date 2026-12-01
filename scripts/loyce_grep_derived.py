#!/usr/bin/env python3
"""Stream a loyce.club address+balance TSV.gz and keep rows whose address
is in output/xy_derived_addresses.txt."""
from __future__ import annotations

import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAND = ROOT / "output/xy_derived_addresses.txt"
META = ROOT / "output/xy_derived_addresses_meta.json"
HITS = ROOT / "output/xy_derived_loyce_hits.tsv"
JSON_OUT = ROOT / "output/xy_derived_loyce_hits.json"

URL = (
    "http://addresses.loyce.club/"
    "blockchair_bitcoin_addresses_and_balance_September_07_2026.tsv.gz"
)


def main() -> int:
    addrs = {line.strip() for line in CAND.read_text().splitlines() if line.strip()}
    meta = json.loads(META.read_text())
    print(f"candidates {len(addrs)}", flush=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "derived-addr-loyce-grep/1.0"})
    t0 = time.time()
    hits: list[tuple[str, str]] = []
    n = 0
    with urllib.request.urlopen(req, timeout=120) as resp:
        with gzip.open(resp, "rt") as fh:
            for line in fh:
                n += 1
                if n == 1 and line.lower().startswith("address"):
                    continue
                addr, _, rest = line.partition("\t")
                addr = addr.strip()
                if addr in addrs:
                    bal = rest.strip().split("\t", 1)[0].strip()
                    hits.append((addr, bal))
                    print(f"HIT {addr} {bal}", flush=True)
                if n % 2_000_000 == 0:
                    print(f"scanned {n} lines, hits {len(hits)}, {time.time()-t0:.0f}s", flush=True)
    HITS.write_text("".join(f"{a}\t{b}\n" for a, b in hits))
    rows = []
    for addr, bal in hits:
        rows.append({"address": addr, "balance_sats": bal, "derived_from": meta.get(addr, [])})
    JSON_OUT.write_text(json.dumps({"source": URL, "scanned_lines": n, "hits": rows}, indent=2) + "\n")
    print(f"DONE scanned={n} hits={len(hits)} seconds={time.time()-t0:.0f}", flush=True)
    print(f"wrote {HITS} {JSON_OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
