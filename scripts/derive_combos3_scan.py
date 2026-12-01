#!/usr/bin/env python3
"""Third-wave weak-entropy / combo keys + loyce scan.

  all-pairs xor/mul of solved k,
  byte-lane replace on k_66/k_70/k_75/k_80,
  lore sha256 + small offset (profanity shape),
  daily sha256(unix) 2009-2017,
  2-bit flips in the low 16 bits of late solved keys,
  unsolved P + sha256(addr/pub/n)*G.
"""
from __future__ import annotations

import gzip
import hashlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_creator_generator import DEFAULT_SEEDS, lore_seeds
from derive_combos_scan import as_k
from export_points_all import encodings, neg, ser_c, sha256, wif
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import G, N, decompress_pubkey, point_add, scalar_mul
from weak_entropy_families import FAMILIES

DUMP = ROOT / "data/blockchair_bitcoin_addresses_and_balance_September_08_2026.tsv.gz"
PREV = (
    ROOT / "output/points_all_loyce_hits.txt",
    ROOT / "output/combo_loyce_hits.tsv",
    ROOT / "output/combo2_loyce_hits.tsv",
)
BYTE_LANE_N = (66, 70, 75, 80)
LOW16_FLIPS_N = (65, 66, 70, 75, 80, 85, 90, 105, 110, 115, 120, 125, 130, 135)


def seed_bytes(item: bytes | int | str) -> bytes:
    if isinstance(item, bytes):
        return item
    if isinstance(item, int):
        n = max(1, (item.bit_length() + 7) // 8)
        return item.to_bytes(n, "big")
    return item.encode()


def main() -> int:
    puzzles = {p.number: p for p in load_puzzles()}
    solved: list[tuple[int, int, tuple[int, int]]] = []
    pubs: list[tuple[int, tuple[int, int], str]] = []
    puzzle_addr = {p.address: p.number for p in puzzles.values()}
    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        if k is not None:
            solved.append((n, k, scalar_mul(k)))
        elif p.public_key:
            pubs.append((n, decompress_pubkey(p.public_key), p.address))

    scalars: dict[str, int] = {}
    points: dict[str, tuple[tuple[int, int], int | None]] = {}

    def add_k(label: str, k: int | None) -> None:
        kk = as_k(k) if k is not None else None
        if kk is None:
            return
        scalars.setdefault(label, kk)

    def add_pt(label: str, pt: tuple[int, int] | None) -> None:
        if pt is None:
            return
        points[label] = (pt, None)

    by_n = {n: k for n, k, _ in solved}

    # all-pairs xor and mul
    for i in range(len(solved)):
        n1, k1, _ = solved[i]
        for j in range(i + 1, len(solved)):
            n2, k2, _ = solved[j]
            add_k(f"{n1}-{n2}:xor", k1 ^ k2)
            add_k(f"{n1}-{n2}:mul", (k1 * k2) % N)

    # byte-lane on selected late keys
    for n in BYTE_LANE_N:
        k = by_n.get(n)
        if k is None:
            continue
        raw = bytearray(k.to_bytes(32, "big"))
        for bi in range(32):
            orig = raw[bi]
            for val in range(256):
                if val == orig:
                    continue
                raw[bi] = val
                add_k(f"{n}:byte{bi}_{val:02x}", int.from_bytes(raw, "big"))
            raw[bi] = orig

    # 2-bit flips in low 16 bits
    for n in LOW16_FLIPS_N:
        k = by_n.get(n)
        if k is None:
            continue
        for a in range(16):
            for b in range(a + 1, 16):
                add_k(f"{n}:flip2_{a}_{b}", k ^ (1 << a) ^ (1 << b))

    # lore sha256 + profanity-style offsets
    seen: set[bytes] = set()
    lore = list(DEFAULT_SEEDS) + list(lore_seeds())
    for idx, item in enumerate(lore):
        raw = seed_bytes(item)
        if raw in seen:
            continue
        seen.add(raw)
        base = int.from_bytes(sha256(raw), "big") % N
        if not base:
            continue
        for off in range(0, 65):
            add_k(f"lore{idx}:p+{off}", (base + off) % N)
            if off:
                add_k(f"lore{idx}:p-{off}", (base - off) % N)

    # daily sha256(unix) 2009-01-03 .. 2017-01-01
    unix_fam = FAMILIES["sha256_unix_seconds"]
    t0 = 1230940800
    t1 = 1483228800
    day = 0
    t = t0
    while t <= t1:
        add_k(f"unix_day{day}", unix_fam.keystream(t, 32))
        t += 86400
        day += 1

    # unsolved P + hash tweaks
    for n, pt, addr in pubs:
        tweaks = [
            (f"{n}:t_addr", sha256(addr.encode())),
            (f"{n}:t_cpub", sha256(ser_c(pt))),
            (f"{n}:t_n", sha256(str(n).encode())),
            (f"{n}:t_hexn", sha256(f"{n:02x}".encode())),
        ]
        for lab, th in tweaks:
            tk = int.from_bytes(th, "big") % N
            tg = scalar_mul(tk)
            add_pt(f"{lab}+", point_add(pt, tg))
            add_pt(f"{lab}-", point_add(pt, neg(tg) if tg else None))

    print(f"scalar labels {len(scalars)} point-only {len(points)}", flush=True)
    k_to_labels: dict[int, list[str]] = {}
    for lab, k in scalars.items():
        k_to_labels.setdefault(k, []).append(lab)
    print(f"unique scalars {len(k_to_labels)}", flush=True)

    tmul = time.time()
    k_to_pt: dict[int, tuple[int, int]] = {}
    for i, k in enumerate(k_to_labels):
        pt = scalar_mul(k)
        if pt is not None:
            k_to_pt[k] = pt
        if (i + 1) % 4000 == 0:
            print(f"  mul {i+1}/{len(k_to_labels)} {time.time()-tmul:.0f}s", flush=True)
    print(f"multiplied {len(k_to_pt)} in {time.time()-tmul:.0f}s", flush=True)

    addr_meta: dict[str, list[str]] = {}
    wifs: list[str] = []
    seen_w: set[str] = set()
    addrs: list[str] = []
    seen_a: set[str] = set()
    puzzle_hits: list[str] = []
    rows = ["label\tk_hex\twif_compressed\tp2pkh_comp\tp2pkh_uncomp\tp2wpkh"]

    def emit(label: str, pt: tuple[int, int], k: int | None) -> None:
        enc = encodings(pt)
        wc = wif(k, True) if k is not None else ""
        kh = f"{k:064x}" if k is not None else ""
        rows.append(
            f"{label}\t{kh}\t{wc}\t{enc['p2pkh_comp']}\t{enc['p2pkh_uncomp']}\t{enc['p2wpkh']}"
        )
        if wc and wc not in seen_w:
            seen_w.add(wc)
            wifs.append(wc)
            wu = wif(k, False)
            if wu not in seen_w:
                seen_w.add(wu)
                wifs.append(wu)
        for a in (
            enc["p2pkh_comp"],
            enc["p2pkh_uncomp"],
            enc["p2wpkh"],
            enc["p2sh_p2wpkh_comp"],
            enc["p2sh_p2wpkh_uncomp"],
            enc["p2tr"],
        ):
            if not a:
                continue
            addr_meta.setdefault(a, []).append(label)
            if a not in seen_a:
                seen_a.add(a)
                addrs.append(a)
            pn = puzzle_addr.get(a)
            if pn is not None:
                puzzle_hits.append(f"{label}\t{a}\t{pn}\t{kh}\t{wc}")

    for k, labels in k_to_labels.items():
        pt = k_to_pt.get(k)
        if pt is None:
            continue
        emit("|".join(labels[:6]), pt, k)
    for lab, (pt, k) in points.items():
        emit(lab, pt, k)

    out = ROOT / "output"
    (out / "combo3_keys.tsv").write_text("\n".join(rows) + "\n")
    (out / "combo3_wifs.txt").write_text("\n".join(wifs) + "\n")
    (out / "combo3_addresses.txt").write_text("\n".join(addrs) + "\n")
    print(f"unique addresses {len(addrs)} WIFs {len(wifs)}", flush=True)
    print(f"puzzle collisions {len(puzzle_hits)}", flush=True)
    for line in puzzle_hits[:12]:
        print(f"  PUZZLE {line}", flush=True)

    prev: set[str] = set()
    for path in PREV:
        if not path.exists():
            continue
        for i, ln in enumerate(path.read_text().splitlines()):
            if not ln.strip():
                continue
            if path.suffix == ".tsv" and i == 0 and ln.startswith("address"):
                continue
            prev.add(ln.split("\t", 1)[0].strip())

    tscan = time.time()
    hits: list[tuple[str, int]] = []
    nscan = 0
    with gzip.open(DUMP, "rt") as fh:
        for line in fh:
            nscan += 1
            if nscan == 1 and line.lower().startswith("address"):
                continue
            addr, _, rest = line.partition("\t")
            addr = addr.strip()
            if addr in seen_a:
                bal = rest.strip().split("\t", 1)[0].strip()
                try:
                    sats = int(bal)
                except ValueError:
                    sats = -1
                hits.append((addr, sats))
                flag = "KNOWN" if addr in prev else "NEW"
                print(f"{flag} {addr} {bal} {addr_meta.get(addr, [''])[0]}", flush=True)
            if nscan % 5_000_000 == 0:
                print(f"scanned {nscan} hits {len(hits)} {time.time()-tscan:.0f}s", flush=True)

    hits.sort(key=lambda x: -x[1])
    hit_rows = ["address\tbalance_sats\tnew\tlabels\twif_compressed"]
    for addr, sats in hits:
        labs = addr_meta.get(addr, [])
        k = None
        for lab in labs:
            for part in lab.split("|"):
                if part in scalars:
                    k = scalars[part]
                    break
            if k is not None:
                break
        hit_rows.append(
            f"{addr}\t{sats}\t{int(addr not in prev)}\t{';'.join(labs[:6])}\t"
            f"{wif(k, True) if k else ''}"
        )
    (out / "combo3_loyce_hits.tsv").write_text("\n".join(hit_rows) + "\n")
    new_hits = [(a, s) for a, s in hits if a not in prev]
    print(
        f"DONE scanned={nscan} loyce_hits={len(hits)} new={len(new_hits)} "
        f"scan_s={time.time()-tscan:.0f}",
        flush=True,
    )
    print("wrote output/combo3_wifs.txt", flush=True)
    print("wrote output/combo3_addresses.txt", flush=True)
    print("wrote output/combo3_loyce_hits.tsv", flush=True)
    if new_hits:
        print("NEW funded:", flush=True)
        for a, s in new_hits:
            print(f"  {s:12d}  {a}  {addr_meta.get(a, [])[:4]}", flush=True)
    else:
        print("no new funded addresses", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
