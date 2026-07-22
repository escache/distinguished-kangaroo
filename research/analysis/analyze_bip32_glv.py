#!/usr/bin/env python3
"""BIP32 mask limbs + chain-code wall + GLV stats for solved Bitcoin puzzles.

Pairs with the diagram:
  papers/figures/fig_bip32_mask_chaincode_glv.svg
  papers/bip32_mask_chaincode_glv.md

Mask model (creator):
  kn = 2^(n-1) | (wn & (2^(n-1) - 1))
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
from pathlib import Path

from kangaroo_solver.ec_decompose import glv_decompose
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N

ROOT = Path(__file__).resolve().parents[2]


def lower_limb(k: int, bits: int) -> int:
    return k & ((1 << (bits - 1)) - 1)


def same_key_overlap(keys: dict[int, int]) -> tuple[int, int]:
    bits = sorted(keys)
    same = tot = 0
    for i in bits:
        for j in bits:
            if j <= i:
                continue
            tot += 1
            mod = 1 << (i - 1)
            if mod and (lower_limb(keys[j], j) % mod) == lower_limb(keys[i], i):
                same += 1
    return same, tot


def tiny_seed_probe(keys: dict[int, int]) -> dict:
    """Demonstrate that 'hits' on tiny puzzles are chance; mid-size stay unmatched."""

    def matches(wk: int, bits: int, pk: int) -> bool:
        lo = 1 << (bits - 1)
        return (lo | (wk & (lo - 1))) == pk

    def hmac_il(seed: bytes, bits: int) -> int:
        return int.from_bytes(hmac.new(seed, str(bits).encode(), hashlib.sha512).digest()[:32], "big") % N

    seeds = [b"", b"bitcoin", hashlib.sha256(b"bitcoin").digest()]
    rows = []
    for seed in seeds:
        hits = [b for b, pk in sorted(keys.items()) if matches(hmac_il(seed, b), b, pk)]
        rows.append(
            {
                "seed_repr": repr(seed[:16]),
                "hits": hits,
                "hits_ge16": [b for b in hits if b >= 16],
            }
        )
    expected_all = sum(1 / (1 << (b - 1)) for b in keys)
    expected_ge16 = sum(1 / (1 << (b - 1)) for b in keys if b >= 16)
    return {
        "rows": rows,
        "expected_random_matches_all": expected_all,
        "expected_random_matches_bits_ge16": expected_ge16,
    }


def glv_stats(keys: dict[int, int]) -> dict:
    nontrivial = []
    k2_zero = 0
    for bits, k in sorted(keys.items()):
        g = glv_decompose(k)
        if g.r2_signed == 0:
            k2_zero += 1
        else:
            nontrivial.append(
                {
                    "bits": bits,
                    "r1": g.r1_signed,
                    "r2": g.r2_signed,
                    "r1_bits": g.r1_bits,
                    "r2_bits": g.r2_bits,
                }
            )
    return {
        "count": len(keys),
        "k2_zero": k2_zero,
        "nontrivial": nontrivial,
    }


def bit_density(keys: dict[int, int], min_width: int = 16) -> float | None:
    dens = []
    for bits, k in keys.items():
        w = bits - 1
        if w < min_width:
            continue
        dens.append(lower_limb(k, bits).bit_count() / w)
    return sum(dens) / len(dens) if dens else None


def run() -> dict:
    puzzles = [p for p in load_puzzles() if p.private_key]
    keys = {p.bits: int(p.private_key, 16) for p in puzzles}
    same, tot = same_key_overlap(keys)
    limbs = {
        str(b): f"{lower_limb(keys[b], b):#x}"
        for b in (1, 5, 10, 20, 40, 65, 70, 130)
        if b in keys
    }
    report = {
        "diagram": "papers/figures/fig_bip32_mask_chaincode_glv.svg",
        "solved": len(keys),
        "bit_range": [min(keys), max(keys)],
        "example_lower_limbs": limbs,
        "same_key_remask_overlap": {"matches": same, "pairs": tot},
        "lower_limb_even_count": sum(1 for b, k in keys.items() if (lower_limb(k, b) & 1) == 0),
        "bit_density_width_ge16": bit_density(keys),
        "seed_probe": tiny_seed_probe(keys),
        "glv": glv_stats(keys),
        "verdict": {
            "recoverable": [
                "wallet_key_n mod 2^(n-1) for every solved n",
                "confirmation that keys are distinct per puzzle",
                "GLV split of masked scalars (speed only)",
            ],
            "not_recoverable_alone": [
                "master seed",
                "chain code (~2^256 behind HMAC-SHA512)",
                "unsolved sibling wallet keys",
                "parent private key",
            ],
        },
    }
    return report


def to_markdown(report: dict) -> str:
    g = report["glv"]
    probe = report["seed_probe"]
    lines = [
        "# BIP32 / chain-code / GLV probe",
        "",
        f"Diagram: [`{report['diagram']}`](../{report['diagram']})",
        "",
        f"- Solved keys loaded: **{report['solved']}** (bits {report['bit_range'][0]}–{report['bit_range'][1]})",
        f"- Same-key re-mask overlaps: **{report['same_key_remask_overlap']['matches']}/{report['same_key_remask_overlap']['pairs']}**",
        f"- Even lower limbs: **{report['lower_limb_even_count']}/{report['solved']}**",
        f"- Bit density (width≥16): **{report['bit_density_width_ge16']:.4f}**"
        if report["bit_density_width_ge16"] is not None
        else "- Bit density: n/a",
        "",
        "## Example lower limbs",
        "",
        "| Puzzle | `wn mod 2^(n-1)` |",
        "|--------|------------------|",
    ]
    for b, hx in report["example_lower_limbs"].items():
        lines.append(f"| #{b} | `{hx}` |")
    lines += [
        "",
        "## Tiny seed probe (chance check)",
        "",
        f"Expected random matches (all): **{probe['expected_random_matches_all']:.3f}**",
        f"Expected random matches (bits≥16): **{probe['expected_random_matches_bits_ge16']:.2e}**",
        "",
    ]
    for row in probe["rows"]:
        lines.append(
            f"- seed `{row['seed_repr']}` → hits {row['hits']} "
            f"(≥16: {row['hits_ge16'] or 'none'})"
        )
    lines += [
        "",
        "## GLV",
        "",
        f"- k2 == 0: **{g['k2_zero']}/{g['count']}**",
        f"- Nontrivial: **{len(g['nontrivial'])}**",
        "",
    ]
    for row in g["nontrivial"]:
        lines.append(
            f"- #{row['bits']}: r1≈{row['r1_bits']}b, r2≈{row['r2_bits']}b "
            f"(`r1={row['r1']}`, `r2={row['r2']}`)"
        )
    lines += [
        "",
        "## Verdict",
        "",
        "Recoverable:",
        *[f"- {x}" for x in report["verdict"]["recoverable"]],
        "",
        "Not recoverable from the known set alone:",
        *[f"- {x}" for x in report["verdict"]["not_recoverable_alone"]],
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out-json",
        type=Path,
        default=ROOT / "output" / "bip32_glv_probe.json",
    )
    ap.add_argument(
        "--out-md",
        type=Path,
        default=ROOT / "output" / "bip32_glv_probe.md",
    )
    args = ap.parse_args()

    report = run()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2) + "\n")
    args.out_md.write_text(to_markdown(report))
    print(to_markdown(report))
    print(f"Wrote {args.out_md}")
    print(f"Wrote {args.out_json}")


if __name__ == "__main__":
    main()
