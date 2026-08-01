#!/usr/bin/env python3
"""Insert known weak keys into a copy of the hash160 index, so a sweep that
finds nothing can be distinguished from a sweep that cannot find anything.

    python3 cuda/spike_index.py loyce.idx spiked.idx \\
        --spike php_mt_rand_legacy:17 --spike glibc_rand:1300000005

Prints the seeds and hash160s it planted; re-run the scanner against the spiked
index over a range containing those seeds and every plant must come back.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scan_weak_entropy_families import address_for, candidate_privkey, key_hash160s  # noqa: E402

# The three forms the CUDA kernel matches on (p2wpkh shares the p2pkh hash160).
FORMS = ("p2pkh", "p2pkh_uncompressed", "p2sh_p2wpkh")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("dest")
    parser.add_argument("--spike", action="append", required=True, metavar="FAMILY:SEED")
    args = parser.parse_args()

    planted = []
    for spec in args.spike:
        family, _, seed = spec.rpartition(":")
        priv = candidate_privkey(family, int(seed))
        if priv is None:
            raise SystemExit(f"{spec}: family rejects that seed")
        h160s = key_hash160s(priv)
        for form in FORMS:
            planted.append((family, int(seed), form, h160s[form]))
            print(f"planted {family} seed={seed} {form} {h160s[form].hex()} {address_for(form, h160s[form])}")

    records = bytearray(Path(args.source).read_bytes())
    if len(records) % 20:
        raise SystemExit("source index size is not a multiple of 20")
    existing = {bytes(records[i : i + 20]) for i in range(0, len(records), 20)}
    fresh = sorted({h for _, _, _, h in planted} - existing)
    merged = sorted([bytes(records[i : i + 20]) for i in range(0, len(records), 20)] + fresh)
    Path(args.dest).write_bytes(b"".join(merged))
    print(f"wrote {len(merged)} records ({len(fresh)} new) to {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
