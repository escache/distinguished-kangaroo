#!/usr/bin/env python3
"""Second-wave combo / weak-entropy keys, then scan the local loyce dump.

New vs derive_combos_scan.py:
  n-bit reverse, in-width 1-bit flips, lifted k_{n-1}|2^{n-1},
  sparse 2^{n-1}+2^i (and a small popcount-3 set),
  full puzzle_mask(solved k -> unsolved n),
  BIP32 m/n from each solved master,
  Electrum-style k + sha256d(index:change:mpk),
  all-pairs xor for n<=40,
  lore-string sha256 + mask,
  Milk Sad mt19937(n) and daily sha256(unix) through 2015.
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
from kangaroo_solver.bip32 import derive_path, master_from_seed, puzzle_mask
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import G, N, decompress_pubkey, point_add, scalar_mul
from weak_entropy_families import FAMILIES
from weak_entropy_prng import mt19937_bytes

DUMP = ROOT / "data/blockchair_bitcoin_addresses_and_balance_September_08_2026.tsv.gz"
PREV_HITS = (
    ROOT / "output/points_all_loyce_hits.txt",
    ROOT / "output/combo_loyce_hits.tsv",
)
SPARSE3_POS = (0, 1, 2, 3, 8, 16, 32)


def sha256d(b: bytes) -> bytes:
    return sha256(sha256(b))


def bitrev(k: int, width: int) -> int:
    v = 0
    for i in range(width):
        if k & (1 << i):
            v |= 1 << (width - 1 - i)
    return v


def seed_bytes(item: bytes | int | str) -> bytes:
    if isinstance(item, bytes):
        return item
    if isinstance(item, int):
        return item.to_bytes((item.bit_length() + 8) // 8 or 1, "big")
    return item.encode()


def main() -> int:
    puzzles = {p.number: p for p in load_puzzles()}
    solved: list[tuple[int, int, tuple[int, int]]] = []
    unsolved: list[int] = []
    pubs: list[tuple[int, tuple[int, int]]] = []
    puzzle_addr = {p.address: p.number for p in puzzles.values()}
    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        if k is not None:
            pt = scalar_mul(k)
            solved.append((n, k, pt))
        else:
            unsolved.append(n)
            if p.public_key:
                pubs.append((n, decompress_pubkey(p.public_key)))

    scalars: dict[str, int] = {}
    points: dict[str, tuple[tuple[int, int], int | None]] = {}

    def add_k(label: str, k: int | None) -> None:
        kk = as_k(k) if k is not None else None
        if kk is None:
            return
        scalars.setdefault(label, kk)

    def add_pt(label: str, pt: tuple[int, int] | None, k: int | None) -> None:
        if pt is None:
            return
        points[label] = (pt, as_k(k) if k is not None else None)

    # n-bit reverse + in-width 1-bit flips of solved k
    for n, k, pt in solved:
        add_k(f"{n}:bitrev", bitrev(k, n))
        for i in range(n):
            add_k(f"{n}:flip{i}", k ^ (1 << i))

    # lifted previous key into next unsolved range
    by_n = {n: (k, pt) for n, k, pt in solved}
    for n in unsolved:
        prev = by_n.get(n - 1)
        if prev:
            add_k(f"{n}:lift_prev", prev[0] | (1 << (n - 1)))

    # sparse in-range keys
    for n in unsolved:
        lo = 1 << (n - 1)
        for i in range(n - 1):
            add_k(f"{n}:sp2_{i}", lo | (1 << i))
        pos = sorted({p for p in SPARSE3_POS if p < n - 1})
        for a in range(len(pos)):
            for b in range(a + 1, len(pos)):
                add_k(f"{n}:sp3_{pos[a]}_{pos[b]}", lo | (1 << pos[a]) | (1 << pos[b]))
        add_k(f"{n}:gray_lo", lo ^ (lo >> 1))

    # full HD-mask of every solved k into every unsolved n
    for n in unsolved:
        for sn, sk, _ in solved:
            add_k(f"mask{n}:k{sn}", puzzle_mask(sk, n))

    # BIP32 m/n and Electrum-style offset from each solved master
    for sn, sk, spt in solved:
        kb = sk.to_bytes(32, "big")
        try:
            master = master_from_seed(kb)
        except ValueError:
            master = None
        mpk = ser_c(spt)
        for n in unsolved:
            if master is not None:
                try:
                    add_k(f"bip32_m{sn}/n{n}h", derive_path(master, f"m/{n}'").key)
                except ValueError:
                    pass
            z = int.from_bytes(sha256d(f"{n}:0:".encode() + mpk), "big")
            add_k(f"electrum_k{sn}/n{n}", (sk + z) % N)
            add_k(f"sha256_k{sn}_n{n}", as_k(sha256(kb + n.to_bytes(4, "big"))))

    # all-pairs xor among small solved keys
    small = [(n, k) for n, k, _ in solved if n <= 40]
    for i in range(len(small)):
        for j in range(i + 1, len(small)):
            n1, k1 = small[i]
            n2, k2 = small[j]
            add_k(f"{n1}-{n2}:xor", k1 ^ k2)

    # lore seeds -> sha256 scalar, BIP32 master, mask into unsolved
    lore: list[bytes | int | str] = list(DEFAULT_SEEDS) + list(lore_seeds())
    seen_lore: set[bytes] = set()
    for idx, item in enumerate(lore):
        raw = seed_bytes(item)
        if raw in seen_lore:
            continue
        seen_lore.add(raw)
        kk = as_k(sha256(raw))
        add_k(f"lore{idx}:sha256", kk)
        try:
            mk = master_from_seed(raw if raw else b"\x00").key
            add_k(f"lore{idx}:bip32m", mk)
        except ValueError:
            mk = None
        if kk:
            for n in (71, 76, 81, 86, 91, 105, 110, 120, 130, 140, 145, 150, 155, 160):
                if n in set(unsolved):
                    try:
                        add_k(f"mask{n}:lore{idx}", puzzle_mask(kk, n))
                    except ValueError:
                        pass

    # Milk Sad mt19937 and daily sha256(unix) for 2015
    unix_fam = FAMILIES["sha256_unix_seconds"]
    for n in list(range(1, 161)) + [2009, 2015, 2019, 1337]:
        add_k(f"mt19937:n{n}", as_k(mt19937_bytes(n & 0xFFFFFFFF, 32)))
    start = 1420070400  # 2015-01-01
    for day in range(366):
        add_k(f"unix2015:{day}", as_k(unix_fam.keystream(start + day * 86400, 32)))
    # genesis week hourly
    g0 = 1231006505
    for h in range(24 * 7):
        add_k(f"genesis_h{h}", as_k(unix_fam.keystream(g0 + h * 3600, 32)))

    # extra P±2^i G on published unsolved pubs
    acc = None
    powg: dict[int, tuple[int, int]] = {}
    for i in range(0, 33):
        acc = G if i == 0 else point_add(acc, acc)
        if acc is not None:
            powg[i] = acc
    for n, pt in pubs:
        for i, gm in powg.items():
            add_pt(f"{n}:P+2^{i}G", point_add(pt, gm), None)
            add_pt(f"{n}:P-2^{i}G", point_add(pt, neg(gm)), None)

    print(f"scalar labels {len(scalars)} point-only {len(points)}", flush=True)
    k_to_labels: dict[int, list[str]] = {}
    for lab, k in scalars.items():
        k_to_labels.setdefault(k, []).append(lab)
    print(f"unique scalars {len(k_to_labels)}", flush=True)

    t0 = time.time()
    k_to_pt: dict[int, tuple[int, int]] = {}
    for i, k in enumerate(k_to_labels):
        pt = scalar_mul(k)
        if pt is not None:
            k_to_pt[k] = pt
        if (i + 1) % 2000 == 0:
            print(f"  mul {i+1}/{len(k_to_labels)} {time.time()-t0:.0f}s", flush=True)
    print(f"multiplied {len(k_to_pt)} in {time.time()-t0:.0f}s", flush=True)

    rows = [
        "label\tk_hex\twif_compressed\twif_uncompressed\tp2pkh_comp\tp2pkh_uncomp\tp2wpkh"
    ]
    addr_meta: dict[str, list[str]] = {}
    wifs: list[str] = []
    seen_w: set[str] = set()
    addrs: list[str] = []
    seen_a: set[str] = set()
    puzzle_hits: list[str] = []

    def emit(label: str, pt: tuple[int, int], k: int | None) -> None:
        enc = encodings(pt)
        wc = wif(k, True) if k is not None else ""
        wu = wif(k, False) if k is not None else ""
        kh = f"{k:064x}" if k is not None else ""
        rows.append(
            f"{label}\t{kh}\t{wc}\t{wu}\t{enc['p2pkh_comp']}\t"
            f"{enc['p2pkh_uncomp']}\t{enc['p2wpkh']}"
        )
        for w in (wc, wu):
            if w and w not in seen_w:
                seen_w.add(w)
                wifs.append(w)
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
        emit("|".join(labels[:8]), pt, k)
    for lab, (pt, k) in points.items():
        emit(lab, pt, k)

    out = ROOT / "output"
    (out / "combo2_keys.tsv").write_text("\n".join(rows) + "\n")
    (out / "combo2_wifs.txt").write_text("\n".join(wifs) + "\n")
    (out / "combo2_addresses.txt").write_text("\n".join(addrs) + "\n")
    (out / "combo2_puzzle_collisions.tsv").write_text(
        "label\taddress\tpuzzle_n\tk_hex\twif_compressed\n"
        + "\n".join(puzzle_hits)
        + "\n"
    )
    print(f"unique addresses {len(addrs)} WIFs {len(wifs)}", flush=True)
    print(f"puzzle-address collisions {len(puzzle_hits)}", flush=True)
    for line in puzzle_hits[:15]:
        print(f"  PUZZLE {line}", flush=True)

    prev: set[str] = set()
    for path in PREV_HITS:
        if not path.exists():
            continue
        for i, ln in enumerate(path.read_text().splitlines()):
            if not ln.strip():
                continue
            if path.suffix == ".tsv" and i == 0 and ln.startswith("address"):
                continue
            prev.add(ln.split("\t", 1)[0].strip())

    t1 = time.time()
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
                print(
                    f"{flag} {addr} {bal} {addr_meta.get(addr, [''])[0]}",
                    flush=True,
                )
            if nscan % 5_000_000 == 0:
                print(
                    f"scanned {nscan} hits {len(hits)} {time.time()-t1:.0f}s",
                    flush=True,
                )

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
            f"{addr}\t{sats}\t{int(addr not in prev)}\t{';'.join(labs[:8])}\t"
            f"{wif(k, True) if k else ''}"
        )
    (out / "combo2_loyce_hits.tsv").write_text("\n".join(hit_rows) + "\n")
    new_hits = [(a, s) for a, s in hits if a not in prev]
    print(
        f"DONE scanned={nscan} loyce_hits={len(hits)} new={len(new_hits)} "
        f"scan_s={time.time()-t1:.0f}",
        flush=True,
    )
    print("wrote output/combo2_wifs.txt", flush=True)
    print("wrote output/combo2_addresses.txt", flush=True)
    print("wrote output/combo2_loyce_hits.tsv", flush=True)
    if new_hits:
        print("NEW funded:", flush=True)
        for a, s in new_hits:
            print(f"  {s:12d}  {a}  {addr_meta.get(a, [])[:4]}", flush=True)
    else:
        print("no new funded addresses", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
