#!/usr/bin/env python3
"""Export all group-map output points for puzzles 1-160.

For every n: the canonical puzzle address.
If a curve point is known (83 solved k, plus published pubs #140/145/150/155/160):

  P, -P
  mP for m = 2..16
  2^i P for i = 5..16  (32P .. 65536P)
  P ± mG for m in 1..8, 16, 32, 64
  λP, λ²P, -λP, -λ²P   (GLV endomorphism; works without k)
  BIP341 key-path Q = evenY(P) + tG

All unordered pairs of known points: Pi+Pj, Pi-Pj.

WIF is filled only when the resulting scalar is known.
No blockchain lookup.

Also writes identity rows (derived point/address equals a puzzle P or address)
and derived scalars that land in an unsolved puzzle range.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_loyce_index import CHARSET, _polymod
from kangaroo_solver.ec_decompose import LAMBDA, apply_beta
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import (
    G,
    N,
    P,
    decompress_pubkey,
    point_add,
    scalar_mul,
)
from verify_scan_hits import b58check, bech32_p2wpkh

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
PM_SET = (1, 2, 3, 4, 5, 6, 7, 8, 16, 32, 64)
WIDE_HEADER = (
    "n\tmap\tn2\thas_priv\tk_hex\twif_compressed\twif_uncompressed\t"
    "x\ty\tp2pkh_comp\tp2pkh_uncomp\tp2wpkh\tp2sh_p2wpkh_comp\t"
    "p2sh_p2wpkh_uncomp\tp2tr"
)


def sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def h160(b: bytes) -> bytes:
    return hashlib.new("ripemd160", sha256(b)).digest()


def b58body(body: bytes) -> str:
    body = body + sha256(sha256(body))[:4]
    n = int.from_bytes(body, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = ALPH[r] + out
    return "1" * (len(body) - len(body.lstrip(b"\x00"))) + out


def wif(k: int | None, comp: bool = True) -> str:
    if k is None:
        return ""
    k %= N
    if not 0 < k < N:
        return ""
    raw = b"\x80" + k.to_bytes(32, "big") + (b"\x01" if comp else b"")
    return b58body(raw)


def ser_c(pt: tuple[int, int]) -> bytes:
    x, y = pt
    return bytes.fromhex(("02" if y % 2 == 0 else "03") + format(x, "064x"))


def ser_u(pt: tuple[int, int]) -> bytes:
    x, y = pt
    return bytes.fromhex("04" + format(x, "064x") + format(y, "064x"))


def bech32(witver: int, prog: bytes, spec: str = "bech32") -> str:
    data = [witver]
    acc = bits = 0
    for byte in prog:
        acc = (acc << 8) | byte
        bits += 8
        while bits >= 5:
            data.append((acc >> bits) & 31)
            bits -= 5
    if bits:
        data.append((acc << (5 - bits)) & 31)
    hrp = "bc"
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    const = 0x2BC830A3 if spec == "bech32m" else 1
    poly = _polymod(expanded + data + [0] * 6) ^ const
    data += [(poly >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in data)


def tagged_hash(tag: str, msg: bytes) -> bytes:
    t = sha256(tag.encode())
    return sha256(t + t + msg)


def tap_output(pt: tuple[int, int], k: int | None) -> tuple[tuple[int, int] | None, int | None]:
    """BIP341 key-path Q = evenY(P) + tG, t = tagged_hash(TapTweak, x)."""
    x, y = pt
    kk = k
    if y % 2:
        pt = (x, (-y) % P)
        kk = (N - k) % N if k is not None else None
    t = int.from_bytes(tagged_hash("TapTweak", x.to_bytes(32, "big")), "big") % N
    tG = scalar_mul(t)
    q = point_add(pt, tG)
    qk = (kk + t) % N if kk is not None else None
    return q, qk


def encodings(pt: tuple[int, int]) -> dict[str, str]:
    pc, pu = ser_c(pt), ser_u(pt)
    hc, hu = h160(pc), h160(pu)
    return {
        "p2pkh_comp": b58check(0x00, hc),
        "p2pkh_uncomp": b58check(0x00, hu),
        "p2wpkh": bech32_p2wpkh(hc),
        "p2sh_p2wpkh_comp": b58check(0x05, h160(bytes.fromhex("0014") + hc)),
        "p2sh_p2wpkh_uncomp": b58check(0x05, h160(bytes.fromhex("0014") + hu)),
        "p2tr": bech32(1, pt[0].to_bytes(32, "big"), "bech32m"),
    }


def puzzle_bit_range(n: int) -> tuple[int, int]:
    if n <= 1:
        return 1, 1
    return 1 << (n - 1), (1 << n) - 1


def bits_of(k: int) -> int:
    return k.bit_length()


def neg(pt: tuple[int, int]) -> tuple[int, int]:
    return (pt[0], (-pt[1]) % P)


def main() -> None:
    puzzles = {p.number: p for p in load_puzzles()}
    lam2 = (LAMBDA * LAMBDA) % N

    known: list[tuple[int, tuple[int, int], int | None]] = []
    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        if k is not None:
            pt = scalar_mul(k)
        elif p.public_key:
            pt = decompress_pubkey(p.public_key)
        else:
            pt = None
        if pt is not None:
            known.append((n, pt, k))

    g_m: dict[int, tuple[int, int]] = {}
    acc = None
    for m in range(1, max(PM_SET) + 1):
        acc = point_add(acc, G)
        if m in PM_SET:
            assert acc is not None
            g_m[m] = acc

    rows: list[str] = [WIDE_HEADER]
    addr_order: list[str] = []
    addr_wif: dict[str, str] = {}
    seen_a: set[str] = set()
    wifs_only: list[str] = []
    seen_w: set[str] = set()
    identities: list[str] = [
        "src_n\tsrc_map\tsrc_n2\tsrc_k\tmatch_n\tmatch_kind\tmatch_address\ttrivial"
    ]
    range_hits: list[str] = [
        "src_n\tsrc_map\tsrc_n2\tk_hex\tbits\trange_n\trange_unsolved\tpuzzle_address"
    ]

    puzzle_by_xy: dict[tuple[int, int], list[int]] = {}
    puzzle_addr: dict[str, int] = {}
    unsolved_n = set()
    for n, p in puzzles.items():
        puzzle_addr[p.address] = n
        if not p.private_key:
            unsolved_n.add(n)
    for n, pt, k in known:
        puzzle_by_xy.setdefault(pt, []).append(n)

    def emit_addr(a: str, wc: str) -> None:
        if not a:
            return
        if a not in seen_a:
            seen_a.add(a)
            addr_order.append(a)
            addr_wif[a] = wc
        elif wc and not addr_wif.get(a):
            addr_wif[a] = wc

    def emit_wif(w: str) -> None:
        if w and w not in seen_w:
            seen_w.add(w)
            wifs_only.append(w)

    def record_identity(
        n: int,
        mapname: str,
        n2: str,
        k: int | None,
        pt: tuple[int, int],
        enc: dict[str, str],
    ) -> None:
        trivial = 0
        if k is not None and k.bit_length() <= 20:
            trivial = 1
        if n <= 20 and (not n2 or n2.isdigit() and int(n2) <= 20):
            trivial = 1
        src_k = f"{k % N:064x}" if k is not None else ""
        hits: list[tuple[int, str]] = []
        matched_p: set[int] = set()
        for pn in puzzle_by_xy.get(pt, []):
            if pn == n and mapname == "P":
                continue
            hits.append((pn, "P"))
            matched_p.add(pn)
        npt = neg(pt)
        for pn in puzzle_by_xy.get(npt, []):
            if pn == n and mapname in ("P", "-P"):
                continue
            hits.append((pn, "-P"))
        for addr_key in ("p2pkh_comp", "p2pkh_uncomp"):
            pn = puzzle_addr.get(enc[addr_key])
            if pn is None:
                continue
            if pn == n and mapname == "P" and addr_key == "p2pkh_comp":
                continue
            if addr_key == "p2pkh_comp" and pn in matched_p:
                continue
            hits.append((pn, addr_key))
        seen_h: set[tuple[int, str]] = set()
        for pn, kind in hits:
            if (pn, kind) in seen_h:
                continue
            seen_h.add((pn, kind))
            identities.append(
                f"{n}\t{mapname}\t{n2}\t{src_k}\t{pn}\t{kind}\t"
                f"{puzzles[pn].address}\t{trivial}"
            )

    def record_range(n: int, mapname: str, n2: str, k: int | None) -> None:
        if k is None:
            return
        kk = k % N
        if not 0 < kk < N:
            return
        b = bits_of(kk)
        rn = b if kk != 1 else 1
        if rn < 1 or rn > 160:
            return
        lo, hi = puzzle_bit_range(rn)
        if not (lo <= kk <= hi):
            return
        range_hits.append(
            f"{n}\t{mapname}\t{n2}\t{kk:064x}\t{b}\t{rn}\t"
            f"{int(rn in unsolved_n)}\t{puzzles[rn].address}"
        )

    def add_point(
        n: int,
        mapname: str,
        pt: tuple[int, int] | None,
        k: int | None,
        n2: str = "",
    ) -> None:
        if pt is None:
            return
        enc = encodings(pt)
        kh = f"{k % N:064x}" if k is not None else ""
        wc = wif(k, True) if k is not None else ""
        wu = wif(k, False) if k is not None else ""
        emit_wif(wc)
        emit_wif(wu)
        x = f"{pt[0]:064x}"
        y = f"{pt[1]:064x}"
        rows.append(
            f"{n}\t{mapname}\t{n2}\t{int(k is not None)}\t{kh}\t{wc}\t{wu}\t{x}\t{y}\t"
            f"{enc['p2pkh_comp']}\t{enc['p2pkh_uncomp']}\t{enc['p2wpkh']}\t"
            f"{enc['p2sh_p2wpkh_comp']}\t{enc['p2sh_p2wpkh_uncomp']}\t"
            f"{enc['p2tr']}"
        )
        for a in (
            enc["p2pkh_comp"],
            enc["p2pkh_uncomp"],
            enc["p2wpkh"],
            enc["p2sh_p2wpkh_comp"],
            enc["p2sh_p2wpkh_uncomp"],
            enc["p2tr"],
        ):
            emit_addr(a, wc)
        record_identity(n, mapname, n2, k, pt, enc)
        record_range(n, mapname, n2, k)

    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        wc = wif(k, True) if k is not None else ""
        wu = wif(k, False) if k is not None else ""
        kh = f"{k:064x}" if k is not None else ""
        rows.append(
            f"{n}\tpuzzle_csv\t\t{int(k is not None)}\t{kh}\t{wc}\t{wu}\t\t\t"
            f"{p.address}\t\t\t\t\t"
        )
        emit_addr(p.address, wc)
        if k is not None:
            emit_wif(wc)
            emit_wif(wu)
            emit_wif(wif(N - k, True))
            emit_wif(wif(N - k, False))

    for n, pt, k in known:
        add_point(n, "P", pt, k)
        add_point(n, "-P", neg(pt), (N - k) % N if k is not None else None)

        cur = pt
        for m in range(2, 17):
            cur = point_add(cur, pt)
            add_point(n, f"{m}P", cur, (m * k) % N if k is not None else None)

        d = pt
        for i in range(1, 17):
            d = point_add(d, d)
            if i >= 5:
                add_point(
                    n,
                    f"2^{i}P",
                    d,
                    ((1 << i) * k) % N if k is not None else None,
                )

        for m in PM_SET:
            gm = g_m[m]
            add_point(
                n,
                f"P+{m}G",
                point_add(pt, gm),
                (k + m) % N if k is not None else None,
            )
            add_point(
                n,
                f"P-{m}G",
                point_add(pt, neg(gm)),
                (k - m) % N if k is not None else None,
            )

        lp = apply_beta(pt)
        lp2 = apply_beta(lp)
        add_point(n, "lamP", lp, (LAMBDA * k) % N if k is not None else None)
        add_point(n, "lam2P", lp2, (lam2 * k) % N if k is not None else None)
        add_point(
            n,
            "-lamP",
            neg(lp),
            ((-LAMBDA) * k) % N if k is not None else None,
        )
        add_point(
            n,
            "-lam2P",
            neg(lp2),
            ((-lam2) * k) % N if k is not None else None,
        )

        q, qk = tap_output(pt, k)
        add_point(n, "tapQ", q, qk)

    for i in range(len(known)):
        ni, pi, ki = known[i]
        for j in range(i + 1, len(known)):
            nj, pj, kj = known[j]
            s = (ki + kj) % N if ki is not None and kj is not None else None
            dlt = (ki - kj) % N if ki is not None and kj is not None else None
            add_point(ni, "P+P", point_add(pi, pj), s, str(nj))
            add_point(ni, "P-P", point_add(pi, neg(pj)), dlt, str(nj))

    out = ROOT / "output"
    (out / "points_all.tsv").write_text("\n".join(rows) + "\n")
    (out / "points_all_addresses.txt").write_text("\n".join(addr_order) + "\n")
    (out / "points_all_wifs.txt").write_text("\n".join(wifs_only) + "\n")
    aligned = [addr_wif.get(a, "") for a in addr_order]
    (out / "points_all_addresses_wifs.txt").write_text(
        "\n".join(aligned) + "\n"
    )
    (out / "points_all_identities.tsv").write_text("\n".join(identities) + "\n")
    unsolved_range = [range_hits[0]] + [
        ln for ln in range_hits[1:] if ln.split("\t")[6] == "1"
    ]
    (out / "points_all_unsolved_range.tsv").write_text(
        "\n".join(unsolved_range) + "\n"
    )
    (out / "points_all_range_hits.tsv").write_text("\n".join(range_hits) + "\n")

    nontriv = [identities[0]] + [
        ln for ln in identities[1:] if ln.rsplit("\t", 1)[-1] == "0"
    ]
    (out / "points_all_identities_nontrivial.tsv").write_text(
        "\n".join(nontriv) + "\n"
    )

    ur_wifs: list[str] = []
    seen_urw: set[str] = set()
    for ln in unsolved_range[1:]:
        khex = ln.split("\t")[3]
        kk = int(khex, 16)
        for w in (wif(kk, True), wif(kk, False)):
            if w not in seen_urw:
                seen_urw.add(w)
                ur_wifs.append(w)
    (out / "points_all_unsolved_range_wifs.txt").write_text(
        "\n".join(ur_wifs) + "\n"
    )

    xy_lines = ["n\tmap\tn2\thas_priv\tx\ty\twif_compressed"]
    for ln in rows[1:]:
        c = ln.split("\t")
        if len(c) < 9 or not c[7]:
            continue
        xy_lines.append(f"{c[0]}\t{c[1]}\t{c[2]}\t{c[3]}\t{c[7]}\t{c[8]}\t{c[5]}")
    (out / "points_all_xy.tsv").write_text("\n".join(xy_lines) + "\n")

    print(f"known points {len(known)}")
    print(f"point-map rows {len(rows) - 1}")
    print(f"unique addresses {len(addr_order)}")
    print(f"unique WIFs {len(wifs_only)}")
    print(f"identity rows {len(identities) - 1}")
    print(f"nontrivial identities {len(nontriv) - 1}")
    print(f"range hits {len(range_hits) - 1}")
    print(f"unsolved-range derived {len(unsolved_range) - 1}")
    print("wrote output/points_all.tsv")
    print("wrote output/points_all_addresses.txt")
    print("wrote output/points_all_wifs.txt")
    print("wrote output/points_all_addresses_wifs.txt")
    print("wrote output/points_all_identities.tsv")
    print("wrote output/points_all_identities_nontrivial.tsv")
    print("wrote output/points_all_unsolved_range.tsv")
    print("wrote output/points_all_unsolved_range_wifs.txt")
    print("wrote output/points_all_range_hits.tsv")
    print("wrote output/points_all_xy.tsv")


if __name__ == "__main__":
    main()
