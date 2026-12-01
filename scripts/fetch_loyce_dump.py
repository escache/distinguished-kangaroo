#!/usr/bin/env python3
"""Resume a loyce.club dump with a few parallel HTTP range connections."""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

URL = (
    "http://addresses.loyce.club/"
    "blockchair_bitcoin_addresses_and_balance_September_08_2026.tsv.gz"
)
OUT = (
    "/home/arialmohan/distinguished-kangaroo-main/data/"
    "blockchair_bitcoin_addresses_and_balance_September_08_2026.tsv.gz"
)
EXPECTED = 1770952838
PARTS = 6
UA = "Mozilla/5.0 (compatible; loyce-dump-fetch/1.1)"
TIMEOUT = 120
RETRIES = 12


def fetch_range(path: str, start: int, end: int, want: int) -> tuple[str, int]:
    have = os.path.getsize(path) if os.path.exists(path) else 0
    if have == want:
        return path, 0
    if have > want:
        os.remove(path)
        have = 0
    got = 0
    while have < want:
        last_err: Exception | None = None
        for attempt in range(1, RETRIES + 1):
            req = urllib.request.Request(
                URL,
                headers={
                    "User-Agent": UA,
                    "Range": f"bytes={start + have}-{end}",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    with open(path, "ab") as fh:
                        while True:
                            chunk = resp.read(1024 * 256)
                            if not chunk:
                                break
                            fh.write(chunk)
                            got += len(chunk)
                            have += len(chunk)
                break
            except Exception as exc:  # noqa: BLE001 — resume loop
                last_err = exc
                time.sleep(min(10, attempt * 1.5))
        else:
            raise RuntimeError(f"range {start}-{end} failed: {last_err}")
        if have < want and last_err is None:
            # short body; try again from new offset
            time.sleep(1)
    return path, got


def main() -> int:
    have = os.path.getsize(OUT) if os.path.exists(OUT) else 0
    if have > EXPECTED:
        print(f"file larger than expected: {have} > {EXPECTED}", flush=True)
        return 1
    if have == EXPECTED:
        print("already complete", flush=True)
        return 0
    remain = EXPECTED - have
    n = min(PARTS, max(1, remain // (512 * 1024)))
    chunk = remain // n
    jobs: list[tuple[str, int, int, int]] = []
    pos = have
    for i in range(n):
        start = pos
        end = EXPECTED - 1 if i == n - 1 else start + chunk - 1
        want = end - start + 1
        path = f"{OUT}.part{i}"
        jobs.append((path, start, end, want))
        pos = end + 1
    print(f"resume at {have} remaining {remain} parts {len(jobs)}", flush=True)
    t0 = time.time()
    got = 0
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futs = [
            pool.submit(fetch_range, path, start, end, want)
            for path, start, end, want in jobs
        ]
        for fut in as_completed(futs):
            path, nbyte = fut.result()
            got += nbyte
            dt = max(time.time() - t0, 1e-6)
            print(
                f"part {os.path.basename(path)} +{nbyte} "
                f"{got/dt/1024:.0f} KiB/s wall",
                flush=True,
            )
    with open(OUT, "ab") as dest:
        for path, start, end, want in jobs:
            size = os.path.getsize(path)
            if size != want:
                print(f"part size mismatch {path} {size} != {want}", flush=True)
                return 1
            with open(path, "rb") as src:
                while True:
                    buf = src.read(1024 * 1024)
                    if not buf:
                        break
                    dest.write(buf)
            os.remove(path)
    size = os.path.getsize(OUT)
    print(f"done size={size} expected={EXPECTED}", flush=True)
    return 0 if size == EXPECTED else 1


if __name__ == "__main__":
    sys.exit(main())
