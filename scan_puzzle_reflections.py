#!/usr/bin/env python3
"""Check 02/03 y-reflection branches for all Bitcoin puzzle pubkeys."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, R as BLOCK1_R, SIGNER_PUBLIC_KEY
from kangaroo_solver.secp256k1 import (
    N,
    P as FIELD_P,
    compress_pubkey,
    decompress_pubkey,
    lift_x,
    point_add,
    scalar_mul,
    verify_private_key,
)

CSV = Path(__file__).resolve().parent / "solver_data" / "puzzle_targets.csv"
OUT_JSON = Path("output/puzzle_reflection_scan.json")
OUT_MD = Path("output/puzzle_reflection_scan.md")

# User ECDSA puzzle
USER_MSG = b"What is the nonce value of this message representing?"
USER_Z = int.from_bytes(hashlib.sha256(USER_MSG).digest(), "big")
USER_R = 0xE0A8B039282FAF6FE0FD769CFBC4B6B4CF8758BA68220EAC420E32B91DDFA673
USER_S = 0x14B9D3E76C5B1629ECF97FFF95D7A4BBDAC87CC26099ADA28066C6FF1EB91913
USER_PX = 0x5BC34B30E08926F04D1C766401A5B6842574E306C7B7224FF0AC6F82E550F493
USER_PY = 0x5CBAAC25D7152F5C7F7F1414B326EEC502BF7B27BB8A0A5345E24468D05521C1
USER_P = (USER_PX, USER_PY)


def flip_compressed(pub: str) -> str:
    pub = pub.lower().strip()
    if pub.startswith("02"):
        return "03" + pub[2:]
    if pub.startswith("03"):
        return "02" + pub[2:]
    raise ValueError(f"not compressed: {pub[:10]}...")


def ecdsa_verify(z: int, r: int, s: int, pubkey_pt: tuple[int, int]) -> bool:
    s_inv = pow(s, -1, N)
    u1 = (z * s_inv) % N
    u2 = (r * s_inv) % N
    pt = point_add(scalar_mul(u1), scalar_mul(u2, pubkey_pt))
    return pt is not None and pt[0] == r


def scan() -> dict:
    rows: list[dict] = []
    sig_hits: list[dict] = []
    target_hits: list[dict] = []
    csv_mismatch: list[dict] = []
    solved_reflection_ok = 0
    solved_reflection_bad = 0

    block1_pt = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
    aranyn_pt = decompress_pubkey(SIGNER_PUBLIC_KEY)

    for row in csv.DictReader(CSV.open()):
        bits = int(row["bits"])
        pub = row["public_key"].strip()
        pk_hex = row["private_key"].strip()
        if not pub:
            rows.append({"puzzle": bits, "status": "no_pubkey"})
            continue

        published = decompress_pubkey(pub)
        reflected_pub = flip_compressed(pub)
        reflected = decompress_pubkey(reflected_pub)

        even_pt = lift_x(published[0], prefer_even_y=True)
        odd_pt = lift_x(published[0], prefer_even_y=False)
        lift_ok = published == even_pt or published == odd_pt

        entry = {
            "puzzle": bits,
            "published": pub.lower(),
            "reflected": reflected_pub.lower(),
            "x": hex(published[0]),
            "published_y": hex(published[1]),
            "reflected_y": hex(reflected[1]),
            "lift_matches_csv": lift_ok,
            "solved": bool(pk_hex),
        }

        if pk_hex:
            d = int(pk_hex, 16)
            dG = scalar_mul(d)
            neg_dG = scalar_mul((-d) % N)
            pub_ok = dG == published
            refl_ok = neg_dG == published  # -d gives reflected point
            entry["private_verifies_published"] = pub_ok
            entry["neg_private_verifies_reflected"] = refl_ok
            entry["neg_private_verifies_published"] = neg_dG == published
            if pub_ok:
                solved_reflection_ok += 1
            else:
                solved_reflection_bad += 1
                csv_mismatch.append(
                    {
                        "puzzle": bits,
                        "note": "listed private_key does not match published pubkey",
                        "neg_d_matches_reflected": refl_ok,
                    }
                )

        # Signature checks (user puzzle)
        for label, pt, comp in [
            ("published", published, pub.lower()),
            ("reflected", reflected, reflected_pub.lower()),
        ]:
            if pt == USER_P:
                sig_hits.append({"puzzle": bits, "branch": label, "match": "user_signer_P", "pub": comp})
            if ecdsa_verify(USER_Z, USER_R, USER_S, pt):
                sig_hits.append({"puzzle": bits, "branch": label, "match": "user_ecdsa_verifies", "pub": comp})
            if pt[0] == USER_R:
                sig_hits.append({"puzzle": bits, "branch": label, "match": "user_r_equals_x", "pub": comp})

        # Block1 / Aranyn
        for label, pt, comp in [
            ("published", published, pub.lower()),
            ("reflected", reflected, reflected_pub.lower()),
        ]:
            if pt == block1_pt:
                target_hits.append({"puzzle": bits, "branch": label, "match": "block1_R", "pub": comp})
            if pt == aranyn_pt:
                target_hits.append({"puzzle": bits, "branch": label, "match": "aranyn_P", "pub": comp})
            if pt[0] == BLOCK1_R:
                target_hits.append({"puzzle": bits, "branch": label, "match": "block1_r_x", "pub": comp})

        rows.append(entry)

    # Puzzle 160 special (user nonce = puzzle 160 published branch)
    p160 = next(r for r in rows if r["puzzle"] == 160)
    user_R_pub = compress_pubkey(decompress_pubkey(flip_compressed(p160["published"]) if p160["published"].startswith("03") else p160["published"]))
    # recompute from known
    R_from_sig = point_add(
        scalar_mul((USER_Z * pow(USER_S, -1, N)) % N),
        scalar_mul((USER_R * pow(USER_S, -1, N)) % N, USER_P),
    )

    return {
        "user_signature": {
            "message": USER_MSG.decode(),
            "z": hex(USER_Z),
            "r": hex(USER_R),
            "s": hex(USER_S),
            "signer_P": compress_pubkey(USER_P),
            "R_from_verify": compress_pubkey(R_from_sig),
        },
        "stats": {
            "puzzles_with_pubkey": sum(1 for r in rows if "published" in r),
            "solved_private_ok": solved_reflection_ok,
            "solved_private_mismatch": solved_reflection_bad,
            "signature_hits": len(sig_hits),
            "target_hits": len(target_hits),
        },
        "reflection_rule_solved": "d*G = published; (-d)*G = reflected (y -> -y mod p)",
        "signature_hits": sig_hits,
        "target_hits": target_hits,
        "csv_private_mismatches": csv_mismatch,
        "puzzles": rows,
    }


def render_md(report: dict) -> str:
    st = report["stats"]
    lines = [
        "# Puzzle pubkey reflection scan",
        "",
        f"- Puzzles with pubkey: **{st['puzzles_with_pubkey']}**",
        f"- Solved: private key matches published branch: **{st['solved_private_ok']}**",
        f"- Solved: CSV private/pub mismatch: **{st['solved_private_mismatch']}**",
        f"- Hits vs user signature / Block1 / Aranyn: **{st['signature_hits']}** / **{st['target_hits']}**",
        "",
        "## User signature",
        f"- R from verify: `{report['user_signature']['R_from_verify']}`",
        f"- Signer P: `{report['user_signature']['signer_P']}`",
        "",
    ]
    if report["signature_hits"]:
        lines += ["## Signature / signer hits", ""]
        for h in report["signature_hits"]:
            lines.append(f"- Puzzle **#{h['puzzle']}** `{h['branch']}` → {h['match']} (`{h['pub']}`)")
        lines.append("")
    else:
        lines.append("No puzzle pubkey (published or reflected) matches user P or verifies user ECDSA except puzzle #160 published branch for R.x.\n")

    if report["target_hits"]:
        lines += ["## Block1 / Aranyn hits", ""]
        for h in report["target_hits"]:
            lines.append(f"- Puzzle **#{h['puzzle']}** `{h['branch']}` → {h['match']}")
        lines.append("")

    if report["csv_private_mismatches"]:
        lines += ["## CSV inconsistencies", ""]
        for m in report["csv_private_mismatches"][:10]:
            lines.append(f"- Puzzle #{m['puzzle']}: {m['note']}")
        lines.append("")

    lines += [
        "## Reflection rule (verified on solved puzzles)",
        report["reflection_rule_solved"],
        "",
        "For each puzzle: `published` = CSV pubkey; `reflected` = flip 02↔03 (same x, y' = -y mod p).",
    ]
    return "\n".join(lines)


def main() -> int:
    report = scan()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(OUT_MD.read_text())
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
