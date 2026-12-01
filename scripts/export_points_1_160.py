#!/usr/bin/env python3
"""Export output-point encodings for puzzles 1-160.

For every n: the canonical puzzle address.
If a curve point is known (solved k or published pubkey): P, -P, 2P, 3P, P+G, P-G
with P2PKH compressed/uncompressed, P2WPKH, P2SH-P2WPKH, P2TR.
WIF is filled only when k is known.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_loyce_index import CHARSET, _polymod
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import (
    N,
    P,
    G,
    GX,
    GY,
    decompress_pubkey,
    point_add,
    scalar_mul,
)
from verify_scan_hits import b58check, bech32_p2wpkh

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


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
            bits -= 5
            data.append((acc >> bits) & 31)
    if bits:
        data.append((acc << (5 - bits)) & 31)
    hrp = "bc"
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    const = 0x2BC830A3 if spec == "bech32m" else 1
    poly = _polymod(expanded + data + [0] * 6) ^ const
    data += [(poly >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in data)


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


def main() -> None:
    puzzles = {p.number: p for p in load_puzzles()}
    neg_g = (GX, (-GY) % P)
    tsv = [
        "n\tmap\thas_priv\tk_hex\twif_compressed\twif_uncompressed\tx\ty\tscript\taddress"
    ]
    addr_only: list[str] = []
    wifs_only: list[str] = []
    seen_a: set[str] = set()
    seen_w: set[str] = set()

    def emit_addr(a: str) -> None:
        if a and a not in seen_a:
            seen_a.add(a)
            addr_only.append(a)

    def emit_wif(w: str) -> None:
        if w and w not in seen_w:
            seen_w.add(w)
            wifs_only.append(w)

    def add_point(n: int, mapname: str, pt: tuple[int, int] | None, k: int | None) -> None:
        if pt is None:
            return
        enc = encodings(pt)
        kh = f"{k % N:064x}" if k else ""
        wc = wif(k, True) if k else ""
        wu = wif(k, False) if k else ""
        emit_wif(wc)
        emit_wif(wu)
        x = f"{pt[0]:064x}"
        y = f"{pt[1]:064x}"
        for script, addr in enc.items():
            tsv.append(
                f"{n}\t{mapname}\t{int(bool(k))}\t{kh}\t{wc}\t{wu}\t{x}\t{y}\t{script}\t{addr}"
            )
            emit_addr(addr)

    for n in range(1, 161):
        p = puzzles[n]
        k = int(p.private_key, 16) if p.private_key else None
        pt = scalar_mul(k) if k is not None else (
            decompress_pubkey(p.public_key) if p.public_key else None
        )
        tsv.append(
            f"{n}\tpuzzle_csv\t{int(bool(k))}\t"
            f"{(f'{k:064x}' if k else '')}\t{(wif(k, True) if k else '')}\t"
            f"{(wif(k, False) if k else '')}\t\t\tpuzzle_csv\t{p.address}"
        )
        emit_addr(p.address)
        if k:
            emit_wif(wif(k, True))
            emit_wif(wif(k, False))
            emit_wif(wif(N - k, True))
            emit_wif(wif(N - k, False))
        if pt is None:
            continue
        add_point(n, "P", pt, k)
        add_point(n, "-P", (pt[0], (-pt[1]) % P), (N - k) % N if k else None)
        p2 = point_add(pt, pt)
        add_point(n, "2P", p2, (2 * k) % N if k else None)
        p3 = point_add(p2, pt) if p2 else None
        add_point(n, "3P", p3, (3 * k) % N if k else None)
        add_point(n, "P+G", point_add(pt, G), (k + 1) % N if k else None)
        add_point(n, "P-G", point_add(pt, neg_g), (k - 1) % N if k else None)

    out = ROOT / "output"
    (out / "points_1_160.tsv").write_text("\n".join(tsv) + "\n")
    (out / "points_1_160_addresses.txt").write_text("\n".join(addr_only) + "\n")
    (out / "points_1_160_wifs.txt").write_text("\n".join(wifs_only) + "\n")
    print(f"tsv rows {len(tsv) - 1}")
    print(f"unique addresses {len(addr_only)}")
    print(f"unique WIFs {len(wifs_only)}")
    print("wrote output/points_1_160.tsv")
    print("wrote output/points_1_160_addresses.txt")
    print("wrote output/points_1_160_wifs.txt")


if __name__ == "__main__":
    main()
