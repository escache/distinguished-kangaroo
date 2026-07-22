#!/usr/bin/env python3
"""
Derive Milk Sad / weak-entropy addresses from the 32-bit libbitcoin clock seed space.

seed_u32 ∈ [0, 2^32)  where  seed_u32 = wall_clock_ns & 0xFFFFFFFF
          → MT19937 → 32-byte entropy → BIP39 → BIP44/49/84 addresses
          → (also) raw entropy as secp256k1 key, Milk Sad cluster P2SH offsets

Full 2^32 milksad-BIP39 derivation is a multi-day CPU farm job. This CLI streams
any [start, end) range to CSV (optionally gzip) so you can shard the space.

Examples:
  # Canonical anchors (incl. Milk Sad test vector seed 0)
  python3 derive_milksad_addresses.py --anchors -o output/milksad_anchors.csv

  # First 10_000 seeds, all address types
  python3 derive_milksad_addresses.py --start 0 --end 10000 -o output/milksad_0_10k.csv.gz

  # Shard for full-space farm (worker 3 of 256)
  python3 derive_milksad_addresses.py --shards 256 --shard-id 3 -o shard3.csv.gz --types raw,cluster

  # Expand gap-limit style receive indices 0..19
  python3 derive_milksad_addresses.py --start 0 --end 100 --receive-count 20 -o gap.csv
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Iterable

from weak_entropy_cluster import cluster_candidates
from weak_entropy_prng import libbitcoin_v36_entropy, verify_milksad_test_vector
from weak_entropy_wallet import milksad_addresses, phpcoinaddress_p2pkh, raw_entropy_p2pkh

ROW_FIELDS = ("seed_u32", "seed_hex", "type", "address")


def derive_seed_rows(
    seed_u32: int,
    types: set[str],
    receive_count: int,
    change_count: int,
) -> list[tuple[int, str, str, str]]:
    seed_u32 &= 0xFFFFFFFF
    seed_hex = f"{seed_u32:08x}"
    rows: list[tuple[int, str, str, str]] = []

    if "milksad" in types:
        addrs = milksad_addresses(
            seed_u32, receive_count=receive_count, change_count=change_count
        )
        for key, addr in addrs.items():
            if key == "mnemonic_prefix":
                continue
            rows.append((seed_u32, seed_hex, f"milksad_{key}", addr))

    if "raw" in types:
        ent = libbitcoin_v36_entropy(seed_u32)
        rows.append((seed_u32, seed_hex, "milksad_raw_p2pkh", raw_entropy_p2pkh(ent)))

    if "cluster" in types:
        for off, addr in cluster_candidates(seed_u32):
            rows.append((seed_u32, seed_hex, f"cluster_off{off}", addr))

    if "php" in types:
        try:
            rows.append((seed_u32, seed_hex, "phpcoinaddress_p2pkh", phpcoinaddress_p2pkh(seed_u32)))
        except Exception:
            pass

    return rows


def _worker(args: tuple[int, frozenset[str], int, int]) -> list[tuple[int, str, str, str]]:
    seed_u32, types, receive_count, change_count = args
    return derive_seed_rows(seed_u32, set(types), receive_count, change_count)


def iter_seeds(start: int, end: int, stride: int) -> Iterable[int]:
    s = start & 0xFFFFFFFF
    e = end & 0xFFFFFFFF
    if end > 0x100000000:
        e = 0x100000000
    while s < e:
        yield s
        s += stride


def open_out(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if str(path).endswith(".gz"):
        return gzip.open(path, "wt", newline="", compresslevel=6)
    return path.open("w", newline="")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=lambda x: int(x, 0), default=0, help="seed_u32 start (inclusive)")
    ap.add_argument("--end", type=lambda x: int(x, 0), default=None, help="seed_u32 end (exclusive); default start+1")
    ap.add_argument("--stride", type=int, default=1)
    ap.add_argument("--anchors", action="store_true", help="Derive seeds 0,1,2,0xFFFFFFFF only")
    ap.add_argument("--full-space", action="store_true", help="Derive entire 0..2^32 (farm job)")
    ap.add_argument("--shards", type=int, default=1, help="Split space into N shards")
    ap.add_argument("--shard-id", type=int, default=0, help="This worker's shard [0, shards)")
    ap.add_argument(
        "--types",
        default="milksad,raw,cluster,php",
        help="Comma list: milksad,raw,cluster,php",
    )
    ap.add_argument("--receive-count", type=int, default=1, help="BIP receive indices per account")
    ap.add_argument("--change-count", type=int, default=0, help="BIP change indices per account")
    ap.add_argument("--workers", type=int, default=1, help="Process pool size")
    ap.add_argument("-o", "--output", type=Path, default=Path("output/milksad_derived.csv"))
    ap.add_argument("--progress-every", type=int, default=1000)
    args = ap.parse_args()

    if not verify_milksad_test_vector():
        print("FAIL: Milk Sad seed-0 entropy test vector mismatch", file=sys.stderr)
        return 2

    types = {t.strip() for t in args.types.split(",") if t.strip()}
    unknown = types - {"milksad", "raw", "cluster", "php"}
    if unknown:
        print(f"Unknown types: {unknown}", file=sys.stderr)
        return 2

    if args.anchors:
        seeds = [0, 1, 2, 0xFFFFFFFF]
    elif args.full_space:
        start, end = 0, 0x100000000
        if args.shards > 1:
            span = 0x100000000 // args.shards
            start = args.shard_id * span
            end = 0x100000000 if args.shard_id == args.shards - 1 else start + span
        seeds = iter_seeds(start, end, args.stride)
        print(
            f"Full-space shard {args.shard_id}/{args.shards}: "
            f"seeds [{start:#x}, {end:#x}) stride={args.stride} types={sorted(types)}",
            flush=True,
        )
    else:
        end = args.end if args.end is not None else (args.start + 1)
        if args.shards > 1:
            span = max(1, (end - args.start) // args.shards)
            start = args.start + args.shard_id * span
            end = end if args.shard_id == args.shards - 1 else start + span
        else:
            start = args.start
        seeds = iter_seeds(start, end, args.stride)
        print(f"Deriving seeds [{start}, {end}) stride={args.stride} types={sorted(types)}", flush=True)

    if isinstance(seeds, list):
        seed_list = seeds
        total_hint = len(seed_list)
    else:
        seed_list = None
        total_hint = None

    t0 = time.time()
    n_seeds = 0
    n_rows = 0
    types_f = frozenset(types)

    with open_out(args.output) as fh:
        w = csv.writer(fh)
        w.writerow(ROW_FIELDS)

        def emit(seed: int) -> int:
            rows = derive_seed_rows(seed, types, args.receive_count, args.change_count)
            w.writerows(rows)
            return len(rows)

        if args.workers <= 1 or (seed_list is not None and len(seed_list) < 8):
            it = seed_list if seed_list is not None else seeds
            for seed in it:
                n_rows += emit(seed)
                n_seeds += 1
                if n_seeds % args.progress_every == 0:
                    rate = n_seeds / max(time.time() - t0, 1e-6)
                    print(f"… {n_seeds} seeds, {n_rows} rows, {rate:.1f} seeds/s", flush=True)
        else:
            it = seed_list if seed_list is not None else seeds
            chunk: list[tuple[int, frozenset[str], int, int]] = []
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for seed in it:
                    chunk.append((seed, types_f, args.receive_count, args.change_count))
                    if len(chunk) >= max(32, args.workers * 8):
                        for rows in pool.map(_worker, chunk, chunksize=8):
                            w.writerows(rows)
                            n_rows += len(rows)
                        n_seeds += len(chunk)
                        chunk.clear()
                        rate = n_seeds / max(time.time() - t0, 1e-6)
                        print(f"… {n_seeds} seeds, {n_rows} rows, {rate:.1f} seeds/s", flush=True)
                if chunk:
                    for rows in pool.map(_worker, chunk, chunksize=8):
                        w.writerows(rows)
                        n_rows += len(rows)
                    n_seeds += len(chunk)

    dt = time.time() - t0
    print(
        f"Done: {n_seeds} seeds → {n_rows} addresses in {dt:.1f}s "
        f"({n_seeds / max(dt, 1e-6):.1f} seeds/s) → {args.output}"
        + (f" (hint total≈{total_hint})" if total_hint else ""),
        flush=True,
    )
    print(
        f"Note: full 2^32 milksad space ≈ {0x100000000} seeds; "
        f"use --full-space --shards N --shard-id i --types raw,cluster for farm shards.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
