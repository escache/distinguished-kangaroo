#!/usr/bin/env python3
"""Try all 160 Bitcoin puzzle private + public keys against Aranyn / Block 1."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from kangaroo_solver.block1 import (
    ADDRESS_COMPRESSED,
    ADDRESS_UNCOMPRESSED,
    A,
    B,
    PUBLIC_KEY_COMPRESSED,
    PUBLIC_KEY_UNCOMPRESSED,
    R,
    SIGNER_PUBLIC_KEY,
    recover_signer_private_key,
    recover_wallet_from_signer,
)
from kangaroo_solver.secp256k1 import decompress_pubkey, verify_private_key

CSV = Path(__file__).resolve().parent / "data" / "puzzle_targets.csv"
OUT_JSON = Path("output/try_all_puzzle_keys.json")
OUT_MD = Path("output/try_all_puzzle_keys.md")


def hash160_hex(pub_hex: str) -> str:
    pub = bytes.fromhex(pub_hex.removeprefix("0x"))
    return hashlib.new("ripemd160", hashlib.sha256(pub).digest()).hexdigest()


R_POINT = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
P_POINT = decompress_pubkey(SIGNER_PUBLIC_KEY)
R_HASH160 = hash160_hex(PUBLIC_KEY_COMPRESSED)
P_HASH160 = hash160_hex(SIGNER_PUBLIC_KEY)
SIGNER_ADDRESS = "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E"


def scan() -> dict:
    priv_hits: list[dict] = []
    priv_linear_hits: list[dict] = []
    pub_hits: list[dict] = []
    addr_hits: list[dict] = []
    hash160_hits: list[dict] = []

    stats = {
        "puzzles_total": 0,
        "with_private_key": 0,
        "with_public_key": 0,
        "with_address_only": 0,
    }

    with open(CSV, newline="") as f:
        for row in csv.DictReader(f):
            bits = int(row["bits"])
            stats["puzzles_total"] += 1
            address = row["address"]
            h160 = row["hash160_compressed"].lower()
            pub = row["public_key"].strip()
            pk_hex = row["private_key"].strip()

            # --- address / hash160 (all 160) ---
            if address in (ADDRESS_UNCOMPRESSED, ADDRESS_COMPRESSED, SIGNER_ADDRESS):
                addr_hits.append(
                    {"puzzle": bits, "address": address, "match": "Aranyn/Block1 address"}
                )
            if h160 == R_HASH160:
                hash160_hits.append({"puzzle": bits, "hash160": h160, "match": "Block1 R hash160"})
            if h160 == P_HASH160:
                hash160_hits.append({"puzzle": bits, "hash160": h160, "match": "Aranyn signer P hash160"})

            # --- public keys (88 in CSV) ---
            if pub:
                stats["with_public_key"] += 1
                pub_l = pub.lower()
                pt = decompress_pubkey(pub)

                if pub_l == PUBLIC_KEY_COMPRESSED.lower():
                    pub_hits.append({"puzzle": bits, "type": "compressed string", "match": "Block1 R"})
                if pub_l == SIGNER_PUBLIC_KEY.lower():
                    pub_hits.append({"puzzle": bits, "type": "compressed string", "match": "Aranyn P"})
                if pub_l == PUBLIC_KEY_UNCOMPRESSED.lower():
                    pub_hits.append({"puzzle": bits, "type": "uncompressed string", "match": "Block1 R"})
                if pt == R_POINT:
                    pub_hits.append({"puzzle": bits, "type": "point", "match": "Block1 R", "pub": pub})
                if pt == P_POINT:
                    pub_hits.append({"puzzle": bits, "type": "point", "match": "Aranyn P", "pub": pub})

                x = pt[0]
                if x == R:
                    pub_hits.append(
                        {
                            "puzzle": bits,
                            "type": "x-coordinate",
                            "match": "r = x(Block1 R)",
                            "x": hex(x),
                        }
                    )
                if verify_private_key(x, PUBLIC_KEY_COMPRESSED):
                    pub_hits.append({"puzzle": bits, "type": "x_as_w", "scalar": hex(x)})
                if verify_private_key(x, SIGNER_PUBLIC_KEY):
                    pub_hits.append({"puzzle": bits, "type": "x_as_d", "scalar": hex(x)})

            else:
                stats["with_address_only"] += 1

            # --- private keys (82 solved) ---
            if not pk_hex:
                continue
            k = int(pk_hex, 16)
            if k <= 0:
                continue
            stats["with_private_key"] += 1

            if pub and not verify_private_key(k, pub):
                pub_hits.append(
                    {
                        "puzzle": bits,
                        "type": "csv_inconsistency",
                        "note": "listed private_key does not match listed public_key",
                    }
                )

            if verify_private_key(k, PUBLIC_KEY_COMPRESSED):
                d = recover_signer_private_key(k)
                priv_hits.append(
                    {
                        "puzzle": bits,
                        "role": "w",
                        "k": hex(k),
                        "partner_d": hex(d),
                        "d_ok": verify_private_key(d, SIGNER_PUBLIC_KEY),
                    }
                )
            if verify_private_key(k, SIGNER_PUBLIC_KEY):
                w = recover_wallet_from_signer(k)
                priv_hits.append(
                    {
                        "puzzle": bits,
                        "role": "d",
                        "k": hex(k),
                        "partner_w": hex(w),
                        "w_ok": verify_private_key(w, PUBLIC_KEY_COMPRESSED),
                    }
                )

            d_lin = recover_signer_private_key(k)
            if verify_private_key(d_lin, SIGNER_PUBLIC_KEY):
                priv_linear_hits.append({"puzzle": bits, "k_as_w": hex(k), "d": hex(d_lin)})
            w_lin = recover_wallet_from_signer(k)
            if verify_private_key(w_lin, PUBLIC_KEY_COMPRESSED):
                priv_linear_hits.append({"puzzle": bits, "k_as_d": hex(k), "w": hex(w_lin)})

            if k == R:
                priv_hits.append({"puzzle": bits, "role": "k_equals_r", "k": hex(k)})

    return {
        "stats": stats,
        "targets": {
            "R_pubkey": PUBLIC_KEY_COMPRESSED,
            "P_pubkey": SIGNER_PUBLIC_KEY,
            "r": hex(R),
            "block1_addresses": [ADDRESS_UNCOMPRESSED, ADDRESS_COMPRESSED],
            "signer_address": SIGNER_ADDRESS,
            "R_hash160": R_HASH160,
            "P_hash160": P_HASH160,
            "A": hex(A),
            "B": hex(B),
        },
        "private_key_hits": priv_hits,
        "private_key_linear_derived_hits": priv_linear_hits,
        "public_key_hits": pub_hits,
        "address_hits": addr_hits,
        "hash160_hits": hash160_hits,
        "summary": {
            "any_w_or_d_found": len(priv_hits) > 0 or len(priv_linear_hits) > 0,
            "any_pubkey_match": len(pub_hits) > 0,
            "any_address_or_hash160_match": len(addr_hits) > 0 or len(hash160_hits) > 0,
        },
    }


def render_md(report: dict) -> str:
    s = report["summary"]
    st = report["stats"]
    lines = [
        "# All puzzle keys vs Aranyn / Block 1",
        "",
        f"- Puzzles scanned: **{st['puzzles_total']}**",
        f"- With private key: **{st['with_private_key']}**",
        f"- With public key in CSV: **{st['with_public_key']}**",
        f"- Address/hash160 only: **{st['with_address_only']}**",
        "",
        "## Results",
        f"- Private key is w or d: **{len(report['private_key_hits'])}**",
        f"- Linear-derived w/d on curve: **{len(report['private_key_linear_derived_hits'])}**",
        f"- Public key matches R/P/r/x: **{len(report['public_key_hits'])}**",
        f"- Address matches: **{len(report['address_hits'])}**",
        f"- hash160 matches: **{len(report['hash160_hits'])}**",
        "",
    ]
    if not any(
        [
            report["private_key_hits"],
            report["private_key_linear_derived_hits"],
            report["public_key_hits"],
            report["address_hits"],
            report["hash160_hits"],
        ]
    ):
        lines.append("**No puzzle key or pubkey matches Block 1 R or Aranyn signer P.**")
    return "\n".join(lines)


def main() -> int:
    report = scan()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(OUT_MD.read_text())
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")
    return 0 if report["summary"]["any_w_or_d_found"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
