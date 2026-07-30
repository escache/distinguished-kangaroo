#!/usr/bin/env python3
"""Diff a keystream dump against the Python models in `weak_entropy_families`.

The Python models are the oracle: their output is asserted against the real
runtimes in `tests/test_weak_entropy_families.py`.  A CUDA port is only allowed
to sweep a family once its keystream matches byte for byte here.

    # host build of the CUDA keystreams (no GPU needed)
    g++ -O2 -I cuda -o keystream_dump cuda/keystream_dump.cpp
    python3 cuda/validate_keystreams.py --cmd ./keystream_dump

    # the same code compiled and run on the device
    nvcc -O3 -arch=sm_120 -o weak_entropy_cuda cuda/weak_entropy_cuda.cu
    python3 cuda/validate_keystreams.py \\
        --cmd "./weak_entropy_cuda --dump-keys --family {family} --start {start}"
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from weak_entropy_families import FAMILIES, family_keystream  # noqa: E402

# Families whose keystream is the private key itself.  The BIP39 families are
# not ported to CUDA, and neither is the V8 state-recovery break.
PORTED = [
    "java_util_random",
    "java_sha1prng",
    "glibc_rand",
    "minstd_rand0",
    "minstd_rand",
    "avr_libc_rand",
    "php_mt_rand",
    "php_mt_rand_legacy",
    "phpcoinaddress_legacy",
    "phpcoinaddress_modern",
    "v8_mwc1616",
    "dotnet_system_random",
    "sha256_unix_seconds",
    "sha256_unix_millis",
]

# Seed windows chosen to hit the paths that have bitten before: the .NET int32
# overflow only shows up on large seeds, the PHP twists only diverge after a
# few draws, and the clock families are only meaningful at wallet-era epochs.
SEED_WINDOWS: dict[str, list[tuple[int, int]]] = {
    "java_util_random": [(0, 64), (1300000000000, 64), (1690000000000, 8)],
    "java_sha1prng": [(0, 64), (1690000000000, 8)],
    "glibc_rand": [(0, 64), (1300000000, 64), (2147483647, 4), (4294967290, 4)],
    "minstd_rand0": [(0, 64), (2147483646, 4)],
    "minstd_rand": [(0, 64), (1690000000, 64)],
    "avr_libc_rand": [(0, 64), (1000000, 8)],
    "php_mt_rand": [(0, 64), (1690000000, 64), (4294967290, 4)],
    "php_mt_rand_legacy": [(0, 64), (1690000000, 64), (4294967290, 4)],
    "phpcoinaddress_legacy": [(0, 64), (1690000000, 64), (4294967290, 4)],
    "phpcoinaddress_modern": [(0, 64), (1690000000, 64)],
    "v8_mwc1616": [(0, 64), (1690000000, 8)],
    "dotnet_system_random": [
        (0, 64),
        (1690000000, 64),
        (2147483647, 4),
        (-2147483648, 8),
        (-1690000000, 8),
    ],
    "sha256_unix_seconds": [(0, 64), (1300000000, 64)],
    "sha256_unix_millis": [(0, 64), (1300000000000, 64)],
}


def python_keystream(family: str, seed: int) -> str | None:
    try:
        return family_keystream(family, seed, 32).hex()
    except Exception:
        return None


def run_dump(cmd_template: str, family: str, start: int, count: int) -> dict[int, str | None]:
    if "{family}" in cmd_template:
        cmd = cmd_template.format(family=family, start=start, count=count)
        argv = shlex.split(cmd)
    else:
        argv = shlex.split(cmd_template) + [family, "--", str(start), str(count)]
    proc = subprocess.run(argv, capture_output=True, text=True, check=True)
    out: dict[int, str | None] = {}
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        out[int(parts[0])] = None if parts[1] == "-" else parts[1]
    return out


def validate(cmd: str, families: list[str]) -> dict:
    results = {}
    for family in families:
        checked = 0
        mismatches = []
        for start, count in SEED_WINDOWS[family]:
            dumped = run_dump(cmd, family, start, count)
            if len(dumped) != count:
                mismatches.append(
                    {"seed": start, "error": f"dump returned {len(dumped)} of {count} seeds"}
                )
                continue
            for seed, got in sorted(dumped.items()):
                want = python_keystream(family, seed)
                checked += 1
                if got != want:
                    mismatches.append({"seed": seed, "python": want, "cuda": got})
        results[family] = {"seeds_checked": checked, "mismatches": mismatches}
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cmd", default="./keystream_dump", help="Dump command; may use {family} {start} {count}")
    parser.add_argument("--families", default=",".join(PORTED))
    parser.add_argument("--json", help="Write the full result here")
    args = parser.parse_args()

    families = [f for f in args.families.split(",") if f]
    for family in families:
        if family not in FAMILIES:
            raise SystemExit(f"unknown family: {family}")
        if family not in SEED_WINDOWS:
            raise SystemExit(f"no seed window defined for {family}")

    results = validate(args.cmd, families)
    failed = 0
    for family, result in results.items():
        bad = len(result["mismatches"])
        failed += bad
        status = "ok" if not bad else f"MISMATCH x{bad}"
        print(f"{family:<24} {result['seeds_checked']:>5} seeds  {status}")
        for item in result["mismatches"][:3]:
            print(f"    {item}")
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2))
    print("all families match the Python model" if not failed else f"{failed} mismatching seeds")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
