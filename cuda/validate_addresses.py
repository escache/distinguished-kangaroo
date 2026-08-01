#!/usr/bin/env python3
"""Diff the CUDA scanner's address derivation against the CPU reference scanner.

`validate_keystreams.py` only proves seed -> 32 key bytes.  This proves the rest
of the pipeline — key -> k*G -> hash160 -> address — against
`scan_weak_entropy_families.key_hash160s()`, for every address form the kernel
can match on.

    python3 cuda/validate_addresses.py --cmd ./weak_entropy_cuda
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cuda.validate_keystreams import PORTED, SEED_WINDOWS  # noqa: E402
from scan_weak_entropy_families import address_for, candidate_privkey, key_hash160s  # noqa: E402

FORMS = ("p2pkh", "p2pkh_uncompressed", "p2sh_p2wpkh", "p2wpkh")


def parse_verify(line: str) -> dict[str, str]:
    out = {}
    for token in line.split():
        if "=" in token:
            key, value = token.split("=", 1)
            out[key] = value
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cmd", default="./weak_entropy_cuda")
    parser.add_argument("--families", default=",".join(PORTED))
    parser.add_argument("--count", type=int, default=16)
    args = parser.parse_args()

    failures = 0
    for family in args.families.split(","):
        checked = 0
        for start, _ in SEED_WINDOWS[family]:
            argv = shlex.split(args.cmd) + ["--family", family, "--verify", "--start", str(start),
                                            "--count", str(args.count)]
            proc = subprocess.run(argv, capture_output=True, text=True, check=True)
            for line in proc.stdout.splitlines():
                got = parse_verify(line)
                seed = int(got["seed"])
                priv = candidate_privkey(family, seed)
                if priv is None:
                    if "rejected" not in line:
                        print(f"  {family} seed={seed}: CUDA derived a key the CPU scanner rejects")
                        failures += 1
                    checked += 1
                    continue
                if "rejected" in line:
                    print(f"  {family} seed={seed}: CUDA rejected a key the CPU scanner accepts")
                    failures += 1
                    continue
                if got["privkey"] != priv.hex():
                    print(f"  {family} seed={seed}: privkey {got['privkey']} != {priv.hex()}")
                    failures += 1
                    continue
                h160s = key_hash160s(priv)
                for form in FORMS:
                    want = address_for(form, h160s[form])
                    if got[form] != want:
                        print(f"  {family} seed={seed} {form}: {got[form]} != {want}")
                        failures += 1
                checked += 1
        print(f"{family:<24} {checked:>4} seeds x {len(FORMS)} address forms  "
              f"{'ok' if not failures else 'FAILED'}")
    print("addresses match the CPU reference scanner" if not failures else f"{failures} mismatches")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
