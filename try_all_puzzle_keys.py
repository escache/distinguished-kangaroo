#!/usr/bin/env python3
"""Try every known Bitcoin puzzle private key against Aranyn / Block 1."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from kangaroo_solver.block1 import (
    A,
    B,
    PUBLIC_KEY_COMPRESSED,
    R,
    SIGNER_PUBLIC_KEY,
    recover_signer_private_key,
    recover_wallet_from_signer,
)
from kangaroo_solver.secp256k1 import N, verify_private_key

OUT = Path("output/try_all_puzzle_keys.json")


def main() -> int:
    hits: list[dict] = []
    derived_hits: list[dict] = []
    tested = 0

    pubkey_hits: list[dict] = []
    x_as_key_hits: list[dict] = []

    with open(Path(__file__).resolve().parent / "data" / "puzzle_targets.csv", newline="") as f:
        for row in csv.DictReader(f):
            bits = int(row["bits"])
            pub = row["public_key"].strip().lower()
            pk_hex = row["private_key"].strip()

            if pub == PUBLIC_KEY_COMPRESSED.lower():
                pubkey_hits.append({"puzzle": bits, "match": "Block1 R pubkey", "address": row["address"]})
            if pub == SIGNER_PUBLIC_KEY.lower():
                pubkey_hits.append({"puzzle": bits, "match": "Aranyn signer P pubkey", "address": row["address"]})
            if pub:
                x = int(pub[2:66], 16)
                if verify_private_key(x, PUBLIC_KEY_COMPRESSED):
                    x_as_key_hits.append({"puzzle": bits, "role": "w", "x_as_scalar": hex(x)})
                if verify_private_key(x, SIGNER_PUBLIC_KEY):
                    x_as_key_hits.append({"puzzle": bits, "role": "d", "x_as_scalar": hex(x)})

            if not pk_hex:
                continue
            k = int(pk_hex, 16)
            if k <= 0:
                continue
            tested += 1

            w_direct = verify_private_key(k, PUBLIC_KEY_COMPRESSED)
            d_direct = verify_private_key(k, SIGNER_PUBLIC_KEY)

            if w_direct:
                d = recover_signer_private_key(k)
                hits.append(
                    {
                        "puzzle": bits,
                        "role": "w (Block 1 key)",
                        "k": hex(k),
                        "partner_d": hex(d),
                        "d_verifies_P": verify_private_key(d, SIGNER_PUBLIC_KEY),
                    }
                )
            if d_direct:
                w = recover_wallet_from_signer(k)
                hits.append(
                    {
                        "puzzle": bits,
                        "role": "d (Aranyn signer)",
                        "k": hex(k),
                        "partner_w": hex(w),
                        "w_verifies_R": verify_private_key(w, PUBLIC_KEY_COMPRESSED),
                    }
                )

            if not w_direct:
                d_lin = recover_signer_private_key(k)
                if verify_private_key(d_lin, SIGNER_PUBLIC_KEY):
                    derived_hits.append(
                        {
                            "puzzle": bits,
                            "assumed": "k as w (linear only)",
                            "k": hex(k),
                            "derived_d": hex(d_lin),
                        }
                    )
            if not d_direct:
                w_lin = recover_wallet_from_signer(k)
                if verify_private_key(w_lin, PUBLIC_KEY_COMPRESSED):
                    derived_hits.append(
                        {
                            "puzzle": bits,
                            "assumed": "k as d (linear only)",
                            "k": hex(k),
                            "derived_w": hex(w_lin),
                        }
                    )

    report = {
        "tested_solved_puzzles": tested,
        "direct_hits": hits,
        "linear_derived_curve_hits": derived_hits,
        "pubkey_identity_hits": pubkey_hits,
        "pubkey_x_as_private_key_hits": x_as_key_hits,
        "summary": {
            "block1_w_found": any(h["role"].startswith("w") for h in hits),
            "signer_d_found": any(h["role"].startswith("d") for h in hits),
            "any_curve_hit": len(hits) > 0 or len(derived_hits) > 0,
            "pubkey_match": len(pubkey_hits) > 0,
        },
        "aranyn_constants": {
            "R_pubkey": PUBLIC_KEY_COMPRESSED,
            "P_pubkey": SIGNER_PUBLIC_KEY,
            "r": hex(R),
            "A": hex(A),
            "B": hex(B),
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2))

    print(f"Tested {tested} solved puzzle keys")
    print(f"Direct hits (k·G = R or P): {len(hits)}")
    print(f"Linear-derived curve hits: {len(derived_hits)}")
    if hits:
        for h in hits:
            print("  HIT", h)
    else:
        print("  No puzzle key is Block 1 w or Aranyn signer d")
    print(f"Wrote {OUT}")
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
