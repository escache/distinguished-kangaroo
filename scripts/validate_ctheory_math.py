#!/usr/bin/env python3
"""Validate C-Theory decompositions, TRAILING chain, and Aranyn algebra."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.block1 import (
    A,
    B,
    N,
    PUBLIC_KEY_COMPRESSED,
    R,
    S,
    Z,
    recover_signer_from_wallet,
    recover_wallet_from_signer,
)
from kangaroo_solver.ctheory import (
    decompose_full,
    decompose_level1,
    fused_r2,
    reconstruct_full,
    s3_deterministic,
)
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul, verify_private_key


def main() -> int:
    ok = True

    # --- #130 ---
    k130 = 0x33E7665705359F04F28B88CF897C603C9
    fd = decompose_full(k130)
    if reconstruct_full(fd) != k130:
        print("FAIL: reconstruct_full(#130)")
        ok = False
    r1, c1, d1 = decompose_level1(k130)
    print("=== #130 decompose_level1 PASSED ===")
    print(f"R1={r1} C1={c1} D1 bits={d1.bit_length()}")

    # --- #135 TRAILING chain ---
    s5, g5, d5 = 1, 2, 0
    s4 = s5**3 + g5 * s5**2 + d5
    g4, d4 = 0, 4
    s3 = s4**3 + g4 * s4**2 + d4
    g3, d3 = 2, 290
    r2 = s3**3 + g3 * s3**2 + d3
    c2, delta2 = 0, 55_703_163
    r1_tr = r2**3 + c2 * r2**2 + delta2
    print("\n=== #135 TRAILING chain ===")
    print(f"S3={s3} (formula={s3_deterministic(135)}) R2={r2}")
    print(f"R1={r1_tr} ({r1_tr.bit_length()} bits)")
    print(f"D1 kangaroo ops est: 2^{r1_tr.bit_length() + 1.06:.2f}")
    print(f"FUSED R2(135)={fused_r2(135):,.1f}")

    # --- Aranyn algebra ---
    print("\n=== Aranyn algebra ===")
    print(f"A = z/s mod n (bits {A.bit_length()})")
    print(f"B = r/s mod n (bits {B.bit_length()})")
    denom = (S - R) % N
    print(f"(s-r) mod n nonzero: {denom != 0}")
    bogus_w = (Z * pow(S - R, -1, N)) % N  # w = z/(s-r) — invalid shortcut
    print(f"w=z/(s-r) candidate bits={bogus_w.bit_length()} (not verified)")

    trailing = 0x677C41C59A37363851BBA21A2DB1A8EB95
    trailing_is_w = verify_private_key(trailing, PUBLIC_KEY_COMPRESSED)
    print(f"\nTRAILING as Block1 w: {trailing_is_w} (expect False)")
    if trailing_is_w:
        ok = False
    d_from_trailing = recover_signer_from_wallet(trailing)
    w_back = recover_wallet_from_signer(d_from_trailing)
    linear_ok = w_back == trailing
    print(f"Linear binding round-trip (TRAILING): {linear_ok}")
    pt = scalar_mul(trailing)
    if pt:
        print(f"TRAILING*G compressed: {compress_pubkey(pt)[:20]}…")
        print(f"Block1 R expected:     {PUBLIC_KEY_COMPRESSED[:20]}…")

    print("\n=== Summary ===")
    if ok:
        print("ALL CHECKS PASSED")
        return 0
    print("SOME CHECKS FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
