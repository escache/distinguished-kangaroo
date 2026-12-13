#!/usr/bin/env python3
"""Derive new combo / weak-entropy keys from puzzles 1-160 and scan loyce.club.

Families here are ones not already in variation_keys.tsv / points_all.tsv:
  hash-of-pub as scalar, endian/xor/n-bit complement, PRNG-seeded keys,
  extra BIP32 paths, pub-as-BIP32-seed, consecutive k xor/mul/hmac,
  creator-style puzzle_mask of those keys into unsolved n,
  extra P±mG on published unsolved pubs.

Then stream the local September 8 funded TSV for hits.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import hmac
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_loyce_index import CHARSET, _polymod
from export_points_all import (
    encodings,
    h160,
    neg,
    ser_c,
    ser_u,
    sha256,
    wif,
)
from kangaroo_solver.bip32 import derive_path, master_from_seed, puzzle_mask
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import G, N, P, decompress_pubkey, point_add, scalar_mul
from weak_entropy_families import FAMILIES

DUMP = ROOT / "data/blockchair_bitcoin_addresses_and_balance_September_08_2026.tsv.gz"
KNOWN_HITS = ROOT / "output/points_all_loyce_hits.txt"
PRNG_IDS = (
    "java_util_random",
    "java_sha1prng",
    "glibc_rand",
    "minstd_rand0",
    "minstd_rand",
    "php_mt_rand",
    "php_mt_rand_legacy",
    "phpcoinaddress_legacy",
    "v8_mwc1616",
    "dotnet_system_random",
    "sha256_unix_seconds",
)
EXTRA_M = tuple(
    m
    for m in list(range(9, 33)) + [48, 49, 63, 65, 96, 128, 192, 256]
    if m not in (1, 2, 3, 4, 5, 6, 7, 8, 16, 32, 64)
)
BIP32_EXTRA = ("m/0/1", "m/1/0", "m/0'/0", "m/44'/0'/0'/0/1", "m/84'/0'/0'/0/1")


def as_k(value: int | bytes) -> int | None:
    if isinstance(value, bytes):
        if len(value) < 32:
            value = value.ljust(32, b"\x00")
        value = int.from_bytes(value[:32], "big")
    k = value % N
    if 0 < k < N:
        return k
    return None


def nibble_swap(k: int) -> int:
    raw = bytearray(k.to_bytes(32, "big"))
    for i, b in enumerate(raw):
        raw[i] = ((b & 0x0F) << 4) | (b >> 4)
    return as_k(bytes(raw)) or 0


def main() -> int:
    puzzles = {p.number: p for p in load_puzzles()}
    known: list[tuple[int, tuple[int, int], int | None]] = []
    solved: list[tuple[int, int, tuple[int, int]]] = []
    unsolved_n: list[int] = []
    puzzle_addr = {p.address: p.number for p in puzzles.values()}
    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        if k is not None:
            pt = scalar_mul(k)
            known.append((n, pt, k))
            solved.append((n, k, pt))
        elif p.public_key:
            pt = decompress_pubkey(p.public_key)
            known.append((n, pt, None))
            unsolved_n.append(n)
        else:
            unsolved_n.append(n)

    scalars: dict[str, int] = {}
    points: dict[str, tuple[tuple[int, int], int | None]] = {}

    def add_k(label: str, k: int | None) -> None:
        if k is None:
            return
        kk = as_k(k)
        if kk is None:
            return
        scalars.setdefault(label, kk)

    def add_pt(label: str, pt: tuple[int, int] | None, k: int | None) -> None:
        if pt is None:
            return
        points[label] = (pt, as_k(k) if k is not None else None)

    # --- hash-of-pub / coord as scalar (WIF even for unsolved pubs) ---
    for n, pt, k in known:
        pc, pu = ser_c(pt), ser_u(pt)
        xb, yb = pt[0].to_bytes(32, "big"), pt[1].to_bytes(32, "big")
        add_k(f"{n}:sha256c", as_k(sha256(pc)))
        add_k(f"{n}:sha256u", as_k(sha256(pu)))
        add_k(f"{n}:sha256x", as_k(sha256(xb)))
        add_k(f"{n}:sha256y", as_k(sha256(yb)))
        add_k(f"{n}:sha256xy", as_k(sha256(xb + yb)))
        add_k(f"{n}:hash256c", as_k(sha256(sha256(pc))))
        add_k(f"{n}:h160pad", as_k(h160(pc) + b"\x00" * 12))
        add_k(f"{n}:sha256n_c", as_k(sha256(f"{n}:".encode() + pc)))
        add_k(f"{n}:sha256addr", as_k(sha256(puzzles[n].address.encode())))
        # BIP32 master from the compressed pub bytes (pub used as seed)
        try:
            add_k(f"{n}:bip32_pubseed", master_from_seed(pc).key)
        except ValueError:
            pass

    # --- endian / xor / complement maps of known k ---
    for n, k, pt in solved:
        kb = k.to_bytes(32, "big")
        add_k(f"{n}:le", as_k(int.from_bytes(kb, "little")))
        add_k(f"{n}:rev", as_k(kb[::-1]))
        add_k(f"{n}:nibswap", nibble_swap(k))
        add_k(f"{n}:xor_n", k ^ n)
        add_k(f"{n}:xor_maskn", k ^ ((1 << n) - 1))
        add_k(f"{n}:nbit_comp", ((1 << n) - k) % N)
        add_k(f"{n}:rot8", as_k(kb[1:] + kb[:1]))
        add_k(f"{n}:sha256dec", as_k(sha256(str(k).encode())))
        add_k(f"{n}:sha256hex", as_k(sha256(f"{k:x}".encode())))
        add_k(f"{n}:hmac_btc", as_k(hmac.new(b"Bitcoin seed", kb, hashlib.sha256).digest()))
        add_k(f"{n}:sha256_puzzle", as_k(sha256(f"Bitcoin puzzle {n}".encode())))
        for path in BIP32_EXTRA:
            try:
                add_k(f"{n}:bip32_{path}", derive_path(master_from_seed(kb), path).key)
            except ValueError:
                pass

    # --- consecutive solved combinations ---
    for i in range(len(solved) - 1):
        n1, k1, _ = solved[i]
        n2, k2, _ = solved[i + 1]
        b1, b2 = k1.to_bytes(32, "big"), k2.to_bytes(32, "big")
        add_k(f"{n1}-{n2}:xor", k1 ^ k2)
        add_k(f"{n1}-{n2}:mul", (k1 * k2) % N)
        add_k(f"{n1}-{n2}:hmac", as_k(hmac.new(b1, b2, hashlib.sha256).digest()))

    # --- weak PRNG seeded from n / low-32(k) / puzzle dates ---
    seeds: list[tuple[str, int]] = []
    for n in range(1, 161):
        seeds.append((f"n{n}", n))
        if n <= 31:
            seeds.append((f"pow2_{n}", 1 << (n - 1)))
    for n, k, _ in solved:
        lo = k & 0xFFFFFFFF
        if lo:
            seeds.append((f"k{n}_lo32", lo))
        hi = (k >> 32) & 0xFFFFFFFF
        if hi:
            seeds.append((f"k{n}_hi32", hi))
    with (ROOT / "data/puzzle_targets.csv").open() as fh:
        for row in csv.DictReader(fh):
            raw = row.get("solve_date", "").strip()
            if not raw:
                continue
            try:
                dt = datetime.strptime(raw, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            unix = int(dt.timestamp())
            seeds.append((f"date_{row['bits']}", unix))
    seeds.append(("t2015_01_15", 1421280000))
    seeds.append(("t2015_01_01", 1420070400))
    seeds.append(("t2019_01_19", 1547856000))  # first 33q2i3 funding era
    seen_seed: set[tuple[str, int]] = set()
    for fam_id in PRNG_IDS:
        fam = FAMILIES[fam_id]
        for slabel, seed in seeds:
            if seed <= 0:
                continue
            key = (fam_id, seed)
            if key in seen_seed:
                continue
            seen_seed.add(key)
            try:
                raw = fam.keystream(seed, 32)
            except Exception:
                continue
            kk = as_k(raw if isinstance(raw, bytes) else bytes(raw))
            add_k(f"{fam_id}:{slabel}", kk)

    # --- creator mask: derived wallet key -> unsolved puzzle range ---
    for n in unsolved_n:
        add_k(f"{n}:lo", 1 << (n - 1) if n > 1 else 1)
        add_k(f"{n}:hi", (1 << n) - 1)
        add_k(f"{n}:lo_plus_n", (1 << (n - 1)) + n)
        add_k(f"{n}:lo_plus_1", (1 << (n - 1)) + 1)
        if n >= 2:
            add_k(f"{n}:lo_plus_half", (1 << (n - 1)) + (1 << (n // 2)))
        for suffix in ("sha256c", "sha256u", "le", "xor_n", "nbit_comp", "hmac_btc"):
            lab = f"{n}:{suffix}"
            if lab in scalars:
                try:
                    add_k(f"mask{n}:{suffix}", puzzle_mask(scalars[lab], n))
                except ValueError:
                    pass
        for sn, sk, _ in solved:
            if sn >= 66 and abs(n - sn) > 5:
                continue
            add_k(f"mask{n}:k{sn}", puzzle_mask(sk, n))
        for fam_id in PRNG_IDS:
            lab = f"{fam_id}:n{n}"
            if lab in scalars:
                try:
                    add_k(f"mask{n}:{fam_id}:n", puzzle_mask(scalars[lab], n))
                except ValueError:
                    pass

    # --- extra P±mG on unsolved published pubs (no WIF) ---
    g_acc = None
    g_m: dict[int, tuple[int, int]] = {}
    for m in range(1, max(EXTRA_M) + 1):
        g_acc = point_add(g_acc, G)
        if m in EXTRA_M:
            assert g_acc is not None
            g_m[m] = g_acc
    for n, pt, k in known:
        if k is not None:
            continue
        for m, gm in g_m.items():
            add_pt(f"{n}:P+{m}G", point_add(pt, gm), None)
            add_pt(f"{n}:P-{m}G", point_add(pt, neg(gm)), None)

    print(f"scalar labels {len(scalars)} point-only labels {len(points)}", flush=True)

    # unique k -> one scalar_mul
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
        if (i + 1) % 1000 == 0:
            print(f"  mul {i+1}/{len(k_to_labels)} {time.time()-t0:.0f}s", flush=True)
    print(f"multiplied {len(k_to_pt)} in {time.time()-t0:.0f}s", flush=True)

    # encodings + puzzle-address collisions
    rows = ["label\tk_hex\twif_compressed\twif_uncompressed\tp2pkh_comp\tp2pkh_uncomp\tp2wpkh\tp2sh_p2wpkh_comp\tp2tr"]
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
            f"{label}\t{kh}\t{wc}\t{wu}\t{enc['p2pkh_comp']}\t{enc['p2pkh_uncomp']}\t"
            f"{enc['p2wpkh']}\t{enc['p2sh_p2wpkh_comp']}\t{enc['p2tr']}"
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
        emit("|".join(labels[:12]), pt, k)
    for lab, (pt, k) in points.items():
        emit(lab, pt, k)

    out = ROOT / "output"
    (out / "combo_keys.tsv").write_text("\n".join(rows) + "\n")
    (out / "combo_wifs.txt").write_text("\n".join(wifs) + "\n")
    (out / "combo_addresses.txt").write_text("\n".join(addrs) + "\n")
    (out / "combo_puzzle_collisions.tsv").write_text(
        "label\taddress\tpuzzle_n\tk_hex\twif_compressed\n" + "\n".join(puzzle_hits) + "\n"
    )
    print(f"unique addresses {len(addrs)} unique WIFs {len(wifs)}", flush=True)
    print(f"puzzle-address collisions {len(puzzle_hits)}", flush=True)
    for line in puzzle_hits[:20]:
        print(f"  PUZZLE {line}", flush=True)

    prev = set()
    if KNOWN_HITS.exists():
        prev = {ln.strip() for ln in KNOWN_HITS.read_text().splitlines() if ln.strip()}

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
                print(f"{flag} {addr} {bal} {addr_meta.get(addr, [''])[0]}", flush=True)
            if nscan % 5_000_000 == 0:
                print(f"scanned {nscan} hits {len(hits)} {time.time()-t1:.0f}s", flush=True)

    hits.sort(key=lambda x: -x[1])
    hit_rows = ["address\tbalance_sats\tnew\tlabels\twif_compressed"]
    for addr, sats in hits:
        labs = addr_meta.get(addr, [])
        k = None
        for lab in labs:
            if lab in scalars:
                k = scalars[lab]
                break
        hit_rows.append(
            f"{addr}\t{sats}\t{int(addr not in prev)}\t{';'.join(labs[:8])}\t"
            f"{wif(k, True) if k else ''}"
        )
    (out / "combo_loyce_hits.tsv").write_text("\n".join(hit_rows) + "\n")
    new_hits = [(a, s) for a, s in hits if a not in prev]
    print(
        f"DONE scanned={nscan} loyce_hits={len(hits)} new={len(new_hits)} "
        f"scan_s={time.time()-t1:.0f}",
        flush=True,
    )
    print("wrote output/combo_keys.tsv", flush=True)
    print("wrote output/combo_wifs.txt", flush=True)
    print("wrote output/combo_addresses.txt", flush=True)
    print("wrote output/combo_loyce_hits.tsv", flush=True)
    if new_hits:
        print("NEW funded:", flush=True)
        for a, s in new_hits:
            print(f"  {s:12d}  {a}  {addr_meta.get(a, [])[:4]}", flush=True)
    else:
        print("no new funded addresses beyond the previous 79", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
