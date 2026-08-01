#!/usr/bin/env python3
"""Recover puzzle #135 private key from Phase-3 D1 (RCKangaroo / kangaroo hit).

Determines the per-slot (r1, c1) from the manifest / current run log so that
D1 hits are reconstructed with the correct cubic primitive for that slot, not a
hard-coded trailing-prime assumption.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import reconstruct_k  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle  # noqa: E402
from kangaroo_solver.secp256k1 import verify_private_key  # noqa: E402

# Backward-compatible fallback for the trailing-prime slot (R2=32003, C2=0,
# Δ2=55703163 → r1) when no manifest/runlog is available.
R1 = 32003**3 + 55703163
C1 = 2


def parse_d1(value: str) -> int:
    value = value.strip()
    if value.lower().startswith("0x"):
        return int(value, 16)
    if re.fullmatch(r"[0-9a-fA-F]+", value):
        return int(value, 16)
    return int(value, 10)


def load_d1_from_file(path: Path) -> int:
    text = path.read_text()
    for pat in (
        r"priv(?:ate)?[_\s]?key[=:\s]+([0-9a-fA-F]+)",
        r"D1[=:\s]+([0-9a-fA-F]+)",
        r"\b([0-9a-fA-F]{1,64})\b",
    ):
        m = re.search(pat, text, re.I)
        if m:
            return parse_d1(m.group(1))
    raise ValueError(f"No D1 / private key hex found in {path}")


def load_manifest(manifest_path: Path | None = None) -> dict | None:
    if manifest_path:
        if manifest_path.is_file():
            return json.loads(manifest_path.read_text())
        return None

    # The running batch always sets CONFIG_DIR.
    config_dir = os.environ.get("CONFIG_DIR")
    if config_dir:
        p = Path(config_dir) / "manifest.json"
        if p.is_file():
            return json.loads(p.read_text())

    # Fall back to the most likely repo location for focus runs.
    p = REPO / "output" / "ctheory_gpu_d1_focus_highn" / "manifest.json"
    if p.is_file():
        return json.loads(p.read_text())

    return None


def find_slot_by_config(config_path: Path, manifest: dict) -> dict | None:
    basename = config_path.name
    for cfg in manifest.get("configs", manifest.get("slots", [])):
        file_field = cfg.get("file", "")
        if basename in file_field or Path(file_field).name == basename:
            return cfg
    return None


def find_slot_by_runlog(runlog: Path, manifest: dict) -> dict | None:
    text = runlog.read_text(errors="ignore")

    # Most precise: match the filename recorded in the run log header (last header = current slot).
    headers = list(re.finditer(r"--- GPU D1 config \d+: (\S+) ---", text))
    for m in reversed(headers):
        basename = m.group(1)
        for cfg in manifest.get("configs", manifest.get("slots", [])):
            file_field = cfg.get("file", "")
            if Path(file_field).name == basename:
                return cfg

    # Otherwise match the actual rckangaroo command (start + q pubkey).
    lines = text.splitlines()
    for line in reversed(lines):
        if line.startswith("CMD:"):
            m = re.search(
                r"-start\s+([0-9a-fA-F]+).*?-pubkey\s+([0-9a-fA-F]+)",
                line,
                re.IGNORECASE,
            )
            if m:
                start = int(m.group(1), 16)
                pub = m.group(2).lower()
                for cfg in manifest.get("configs", manifest.get("slots", [])):
                    if (
                        cfg.get("d1_lo") == start
                        and str(cfg.get("q", "")).lower() == pub
                    ):
                        return cfg
            break

    return None


def resolve_r1_c1(args: argparse.Namespace) -> tuple[int, int]:
    """Return (r1, c1) for the slot that produced RESULTS.TXT."""
    manifest = load_manifest(args.manifest)

    if manifest and args.config:
        slot = find_slot_by_config(args.config, manifest)
        if slot:
            return int(slot["r1"]), int(slot["c1"])
        print(f"warning: {args.config.name} not found in manifest", file=sys.stderr)

    if manifest:
        run_log = args.run_log
        candidates = []
        if run_log:
            candidates.append(run_log)
        if args.file:
            candidates.append(args.file.parent / "run.log")
        candidates.append(Path("/root/dk/run.log"))
        candidates.append(REPO / "run.log")
        for cand in candidates:
            if cand.is_file():
                slot = find_slot_by_runlog(cand, manifest)
                if slot:
                    return int(slot["r1"]), int(slot["c1"])
        if args.config:
            # Run log not synced yet; try a direct filename lookup one more time.
            slot = find_slot_by_config(args.config, manifest)
            if slot:
                return int(slot["r1"]), int(slot["c1"])

    print(
        "warning: could not determine per-slot (r1, c1) from manifest/runlog; "
        "using trailing-prime fallback (verify may fail for other slots)",
        file=sys.stderr,
    )
    return R1, C1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "d1",
        nargs="?",
        help="D1 hex from RCKangaroo RESULTS (or decimal)",
    )
    ap.add_argument(
        "-f",
        "--file",
        type=Path,
        help="Read D1 from RESULTS.TXT or similar",
    )
    ap.add_argument(
        "-c",
        "--config",
        type=Path,
        help="GPU D1 config file for this slot (used to look up r1/c1)",
    )
    ap.add_argument(
        "-m",
        "--manifest",
        type=Path,
        help="Path to manifest.json (default: CONFIG_DIR/manifest.json)",
    )
    ap.add_argument(
        "--run-log",
        type=Path,
        help="Path to the batch run.log (default: /root/dk/run.log or solved file's parent/run.log)",
    )
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("output/SOLVED.txt"),
        help="Write verified k135 here (default: output/SOLVED.txt)",
    )
    args = ap.parse_args()

    if args.file:
        d1 = load_d1_from_file(args.file)
    elif args.d1:
        d1 = parse_d1(args.d1)
    else:
        ap.error("provide D1 hex or --file RESULTS.TXT")

    r1, c1 = resolve_r1_c1(args)
    k = reconstruct_k(r1, c1, d1)
    p = get_puzzle(135)
    if not p or not p.public_key:
        print("puzzle #135 missing from database", file=sys.stderr)
        return 1

    ok = verify_private_key(k, p.public_key)
    in_range = p.range_min <= k <= p.range_max

    print(f"D1      = {d1}")
    print(f"r1      = {r1}")
    print(f"c1      = {c1}")
    print(f"k135    = {k:#x}")
    print(f"address = {p.address}")
    print(f"verify  = {'PASS' if ok else 'FAIL'}")
    print(f"in_range= {in_range}")

    if ok and in_range:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            f"puzzle=135\nprivate_key={k:064x}\naddress={p.address}\nD1={d1}\n"
        )
        print(f"written → {args.out}")
        return 0

    # A leftover RESULTS.TXT that failed verification would otherwise be
    # re-processed on the next slot with the wrong (r1, c1). Move it aside
    # so it can't fire again while keeping the raw data for analysis.
    if args.file and args.file.is_file():
        fail_dir = REPO / "output" / "unverified_results"
        fail_dir.mkdir(parents=True, exist_ok=True)
        stamp = int(time.time())
        fail_path = fail_dir / f"{args.file.name}.{stamp}.fail"
        try:
            shutil.move(str(args.file), str(fail_path))
            print(f"stale/unverified result moved → {fail_path}")
        except Exception as e:
            print(f"warning: could not move stale result: {e}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
