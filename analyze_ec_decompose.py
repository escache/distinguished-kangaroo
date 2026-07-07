#!/usr/bin/env python3
"""Try elliptic-curve decomposition (GLV + ECDSA linear) vs C-Theory cubic."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.block1 import A, B, R, S, Z, recover_signer_from_wallet, recover_wallet_from_signer
from kangaroo_solver.ctheory import decompose_full, fused_r2
from kangaroo_solver.ec_decompose import (
    BETA,
    LAMBDA,
    compare_ctheory_vs_glv,
    ecdsa_linear_decompose,
    glv_decompose,
    glv_verify_point,
    glv_verify_scalar,
)
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N, scalar_mul, verify_private_key


def run_glv_self_test() -> list[str]:
    errors: list[str] = []
    samples = [1, 42, N - 1, 2**130, 2**200]
    # Add one known puzzle key
    for p in load_puzzles():
        if p.bits == 130 and p.private_key:
            samples.append(int(p.private_key, 16))
            break
    for k in samples:
        g = glv_decompose(k)
        if not glv_verify_scalar(g):
            errors.append(f"scalar fail k_bits={k.bit_length()}")
        if not glv_verify_point(k):
            errors.append(f"point fail k_bits={k.bit_length()}")
        # Half-length bound applies to signed magnitude (puzzle keys may have r2=0)
        if g.r1_bits > 129 or g.r2_bits > 129:
            errors.append(f"bound fail k_bits={k.bit_length()}: r1={g.r1_bits}b r2={g.r2_bits}b")
    return errors


def run_puzzle_table(ns: list[int]) -> list[dict]:
    by_n = {p.bits: p for p in load_puzzles() if p.private_key}
    rows: list[dict] = []
    for n in ns:
        p = by_n.get(n)
        if not p:
            continue
        k = int(p.private_key, 16)
        row = compare_ctheory_vs_glv(k)
        row["n"] = n
        rows.append(row)
    return rows


def run_block1_linear_demo() -> dict:
    """ECDSA linear decomposition — no ECDLP if one key is known."""
    # Hypothetical signer key (demo only; real d unknown)
    demo_signer = 0xDEADBEEF
    w = recover_wallet_from_signer(demo_signer)
    d_lin = ecdsa_linear_decompose(Z, R, S, demo_signer)
    w_back = recover_signer_from_wallet(w)
    return {
        "formula": "w ≡ (z/s) + (r/s)·d  (mod n)",
        "A_z_over_s": hex(A),
        "B_r_over_s": hex(B),
        "demo_signer_d": hex(demo_signer),
        "recovered_w": hex(w),
        "linear_verify": d_lin.verify(),
        "roundtrip_signer": hex(w_back),
        "note": "Knowing w (Block1 key) instantly gives signer d — no kangaroo.",
    }


def markdown_report(rows: list[dict], glv_errors: list[str], block1: dict) -> str:
    lines = [
        "# Elliptic Curve Decomposition vs C-Theory",
        "",
        "## GLV self-test (secp256k1 endomorphism)",
        "",
        f"- λ = `{hex(LAMBDA)}`",
        f"- β = `{hex(BETA)}`",
        f"- Errors: **{len(glv_errors)}**" + (f" — {glv_errors}" if glv_errors else " — all pass"),
        "",
        "## Two decomposition layers (not interchangeable)",
        "",
        "| Layer | Domain | Formula | Purpose |",
        "|-------|--------|---------|---------|",
        "| **C-Theory** | Integer key structure | `k = R1³+C1·R1²+D1` | Puzzle search / hierarchy |",
        "| **GLV (EC)** | Scalar mod n | `k ≡ r1 + λ·r2` | Faster `k·G` (2×128-bit muls) |",
        "| **ECDSA linear** | Signature algebra | `w ≡ A + B·d` | Nonce recovery when d known |",
        "",
        "## Puzzle key comparison",
        "",
        "| N | C R1 bits | C R2 | GLV r1 bits | GLV r2 bits | c1 (GLV) | c2 (GLV) |",
        "|---|-----------|--------|------------|-------------|----------|----------|",
    ]
    for r in rows:
        c = r["ctheory"]
        g = r["glv"]
        lines.append(
            f"| {r['n']} | {c['r1_bits']} | {c['r2']:,} | {g['r1_signed_bits']} | "
            f"{g['r2_signed_bits']} | `{g['c1'] & ((1<<64)-1):x}…` | `{g['c2'] & ((1<<64)-1):x}…` |"
        )
    lines.extend([
        "",
        "> GLV `r1/r2` are **not** C-Theory `R1/R2`. Same names, different math.",
        "",
        "## Block 1 ECDSA linear decomposition",
        "",
        f"- {block1['formula']}",
        f"- A = z/s = `{block1['A_z_over_s']}`",
        f"- B = r/s = `{block1['B_r_over_s']}`",
        f"- Demo linear verify: **{block1['linear_verify']}**",
        f"- {block1['note']}",
        "",
        "## When to use which",
        "",
        "1. **Hunt Bitcoin puzzle private keys** → C-Theory cubic (R2, C2, Δ2, C1, D1).",
        "2. **Speed up scalar multiplication** on secp256k1 → GLV split inside libsecp256k1.",
        "3. **Aranyn / manual-nonce signature** → linear `w = A + B·d`; solve for w if d known (or vice versa).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="EC decomposition analysis")
    ap.add_argument("-o", type=Path, default=Path("output/ec_decompose_report.md"))
    ap.add_argument("--json", type=Path, default=Path("output/ec_decompose_report.json"))
    ap.add_argument("--tiers", type=int, nargs="*", default=[67, 75, 100, 130, 135])
    ap.add_argument("--demo-k", type=lambda x: int(x, 0), help="Decompose a single scalar k (decimal or 0x hex)")
    args = ap.parse_args()

    glv_errors = run_glv_self_test()
    rows = run_puzzle_table(args.tiers)
    block1 = run_block1_linear_demo()

    if args.demo_k is not None:
        k = args.demo_k % N
        g = glv_decompose(k)
        full = decompose_full(k)
        print(f"k bits: {k.bit_length()}")
        print(f"GLV: r1={g.r1_signed} ({g.r1_bits}b)  r2={g.r2_signed} ({g.r2_bits}b)")
        print(f"     c1={g.c1}  c2={g.c2}  scalar_ok={glv_verify_scalar(g)}  point_ok={glv_verify_point(k)}")
        print(f"C-Theory: R1={full.r1} C1={full.c1} D1={full.d1}")
        print(f"          R2={full.r2} C2={full.c2} Δ2={full.delta2}")

    report = markdown_report(rows, glv_errors, block1)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    payload = {
        "glv_self_test_errors": glv_errors,
        "puzzle_rows": rows,
        "block1_linear": block1,
        "constants": {"lambda": hex(LAMBDA), "beta": hex(BETA)},
    }
    args.json.write_text(json.dumps(payload, indent=2))
    print(report)
    return 1 if glv_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
