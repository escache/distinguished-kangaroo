#!/usr/bin/env python3
"""
ECDSA vs Schnorr vs BIP340 analysis on Aranyn constants.

Covers:
  1. ECDSA verification vs forced Schnorr / BIP340 (mismatch demo)
  2. Nonce-reuse and known-w attack walkthroughs (synthetic + Aranyn formulas)
  3. e = H(R || P || m) consistency checks
  4. How MuSig / BIP340 would differ if the puzzle were written today
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from kangaroo_solver.block1 import (
    A,
    B,
    MESSAGE,
    PUBLIC_KEY_COMPRESSED,
    R,
    S,
    SIGNER_PUBLIC_KEY,
    Z,
    recover_signer_private_key,
    recover_wallet_from_signer,
)
from kangaroo_solver.secp256k1 import (
    G,
    N,
    compress_pubkey,
    decompress_pubkey,
    point_add,
    scalar_mul,
)

OUT_JSON = Path("output/schnorr_ecdsa_aranyn_compare.json")
OUT_MD = Path("output/schnorr_ecdsa_aranyn_compare.md")


def tagged_hash(tag: str, msg: bytes) -> bytes:
    tag_hash = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()


def vanilla_schnorr_challenge(r_point: tuple[int, int], p_point: tuple[int, int], m: bytes) -> int:
    """Classic e = H(R || P || m) with compressed encodings."""
    r_bytes = bytes.fromhex(compress_pubkey(r_point)[2:])
    p_bytes = bytes.fromhex(compress_pubkey(p_point)[2:])
    digest = hashlib.sha256(r_bytes + p_bytes + m).digest()
    return int.from_bytes(digest, "big") % N


def bip340_challenge(rx: int, px: int, m: bytes) -> int:
    """BIP340 challenge on x-only 32-byte coordinates."""
    payload = rx.to_bytes(32, "big") + px.to_bytes(32, "big") + m
    return int.from_bytes(tagged_hash("BIP0340/challenge", payload), "big") % N


def verify_ecdsa_aranyn() -> dict:
    """ECDSA: s·w·G = z·G + r·P  <=>  w·G = s⁻¹(z·G + r·P)."""
    r_pt = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
    p_pt = decompress_pubkey(SIGNER_PUBLIC_KEY)
    s_inv = pow(S, -1, N)
    rhs = point_add(scalar_mul((Z * s_inv) % N), scalar_mul((R * s_inv) % N, p_pt))
    ok = rhs == r_pt
    return {
        "scheme": "ECDSA (Aranyn DER)",
        "equation": "w·G = s⁻¹(z·G + r·P)  with  r=x(R), w=manual nonce",
        "point_check_ok": ok,
        "r_equals_x_block1": R == r_pt[0],
        "linear_form": f"w ≡ A + B·d  (A={A:#x}, B={B:#x})",
    }


def forced_schnorr_checks() -> dict:
    """Treat published (r,s) as Schnorr — show verification fails."""
    r_pt = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
    p_pt = decompress_pubkey(SIGNER_PUBLIC_KEY)
    e_vanilla = vanilla_schnorr_challenge(r_pt, p_pt, MESSAGE)
    e_bip340 = bip340_challenge(R, p_pt[0], MESSAGE)

    results = {}
    for label, e in (("vanilla", e_vanilla), ("bip340", e_bip340)):
        lhs = scalar_mul(S)
        rhs = point_add(r_pt, scalar_mul(e, p_pt))
        results[label] = {
            "assumed_scheme": f"forced Schnorr ({label})",
            "e": hex(e),
            "check": "s·G == R + e·P",
            "ok": lhs == rhs,
            "note": "Published s is ECDSA, not Schnorr — expect False",
        }

    return {
        "forced_vanilla": results["vanilla"],
        "forced_bip340": results["bip340"],
        "published_s_is_ecdsa": True,
        "ecdsa_s": hex(S),
        "vanilla_e_from_hash": hex(e_vanilla),
        "bip340_e_from_hash": hex(e_bip340),
    }


def same_keys_both_schemes() -> dict:
    """Same synthetic (w,d) on Aranyn message: ECDSA s vs Schnorr s'."""
    w = 0x0F0E0D0C0B0A0908070605040302010F0E0D0C0B0A090807060504030201
    d = 0x1234567890ABCDEF1234567890ABCDEF1234567890ABCDEF1234567890AB
    p_pt = scalar_mul(d)
    r_pt = scalar_mul(w)
    r = r_pt[0]
    e_v = vanilla_schnorr_challenge(r_pt, p_pt, MESSAGE)
    e_b = bip340_challenge(r, p_pt[0], MESSAGE)
    s_ecdsa = (pow(w, -1, N) * (Z + r * d)) % N
    s_schnorr_v = (w + e_v * d) % N
    s_schnorr_b = (w + e_b * d) % N
    return {
        "demo_w": hex(w),
        "demo_d": hex(d),
        "aranyn_published_s": hex(S),
        "synthetic_ecdsa_s_same_message": hex(s_ecdsa),
        "synthetic_schnorr_vanilla_s": hex(s_schnorr_v),
        "synthetic_schnorr_bip340_s": hex(s_schnorr_b),
        "published_s_equals_synthetic_ecdsa": s_ecdsa == S,
        "note": (
            "Published Aranyn s matches ECDSA form for unknown real w,d — "
            "not equal to demo scalars above."
        ),
    }


def synthetic_nonce_reuse_walkthrough() -> dict:
    """Demonstrate attacks with toy scalars (not Aranyn secrets)."""
    d = 0x1234567890ABCDEF1234567890ABCDEF1234567890ABCDEF1234567890AB
    k = 0x0F0E0D0C0B0A0908070605040302010F0E0D0C0B0A090807060504030201
    p_pt = scalar_mul(d)
    r_pt = scalar_mul(k)
    r = r_pt[0]

    m1 = b"message one"
    m2 = b"message two"
    z1 = int.from_bytes(hashlib.sha256(m1).digest(), "big")
    z2 = int.from_bytes(hashlib.sha256(m2).digest(), "big")

    # ECDSA two sigs, same k
    s1 = (pow(k, -1, N) * (z1 + r * d)) % N
    s2 = (pow(k, -1, N) * (z2 + r * d)) % N
    k_rec_ecdsa = ((z1 - z2) * pow(s1 - s2, -1, N)) % N
    d_rec_ecdsa = ((s1 * k_rec_ecdsa - z1) * pow(r, -1, N)) % N

    # Schnorr two sigs, same k
    e1 = vanilla_schnorr_challenge(r_pt, p_pt, m1)
    e2 = vanilla_schnorr_challenge(r_pt, p_pt, m2)
    schnorr_s1 = (k + e1 * d) % N
    schnorr_s2 = (k + e2 * d) % N
    d_rec_schnorr = ((schnorr_s1 - schnorr_s2) * pow(e1 - e2, -1, N)) % N
    k_rec_schnorr = (schnorr_s1 - e1 * d_rec_schnorr) % N

    # Aranyn known-w formula (symbolic check with synthetic w=k stand-in for demo)
    w_demo = k
    d_from_w = recover_signer_private_key(w_demo)  # algebra on Aranyn constants only
    # For Aranyn formula demo with real constants but fake w:
    w_fake = 0xDEADBEEF
    d_fake = recover_signer_private_key(w_fake)
    w_back = recover_wallet_from_signer(d_fake)

    return {
        "ecdsa_nonce_reuse": {
            "scenario": "Two ECDSA signatures, same nonce k, same key d",
            "k_recovered": hex(k_rec_ecdsa),
            "d_recovered": hex(d_rec_ecdsa),
            "k_match": k_rec_ecdsa == k,
            "d_match": d_rec_ecdsa == d,
            "formula": "k = (z1-z2)/(s1-s2),  d = (s1·k-z1)/r",
        },
        "schnorr_nonce_reuse": {
            "scenario": "Two Schnorr signatures, same nonce k, same key d",
            "d_recovered": hex(d_rec_schnorr),
            "k_recovered": hex(k_rec_schnorr),
            "d_match": d_rec_schnorr == d,
            "k_match": k_rec_schnorr == k,
            "formula": "d = (s1-s2)/(e1-e2),  k = s1 - e1·d",
        },
        "aranyn_known_w": {
            "scenario": "If Block 1 key w were known (Aranyn ECDSA binding)",
            "formula": "d = (s·w - z)·r⁻¹",
            "demo_with_fake_w": hex(w_fake),
            "d_from_fake_w": hex(d_fake),
            "roundtrip_w": hex(w_back),
            "roundtrip_ok": w_back == w_fake,
            "note": "Real w unknown; demo uses arbitrary w_fake to show algebra only",
        },
    }


def e_consistency_analysis() -> dict:
    """Compare hash challenges to what ECDSA implicitly encodes."""
    r_pt = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
    p_pt = decompress_pubkey(SIGNER_PUBLIC_KEY)
    e_v = vanilla_schnorr_challenge(r_pt, p_pt, MESSAGE)
    e_b = bip340_challenge(R, p_pt[0], MESSAGE)

    # ECDSA does not expose e; implied relation if we define e_ecdsa such that
    # s = w + e·d would hold: e_implied = (s - w)/d — needs w,d.
    # Instead show: for ECDSA, s·w = z + r·d  vs Schnorr s = w + e·d
    return {
        "message_sha256_z": hex(Z),
        "vanilla_e": hex(e_v),
        "bip340_e": hex(e_b),
        "ecdsa_uses_r_not_e": (
            "ECDSA binds via r=x(k·G) and s=k⁻¹(z+r·d). "
            "No challenge hash e appears in DER."
        ),
        "if_you_compute_e_anyway": {
            "vanilla_e": hex(e_v),
            "meaning": "H(R||P||m) is well-defined but unrelated to published ECDSA s",
            "would_need_schnorr_s": "s' = w + e·d (unknown w,d)",
            "published_ecdsa_s": hex(S),
        },
        "r_is_not_hash": (
            "r = 0x96b538… is x(Block1 pubkey), not H(·). "
            "Puzzle [X] points at on-chain pubkey x-coordinate."
        ),
    }


def modern_rewrite_comparison() -> dict:
    """How BIP340 / MuSig would differ for the same story today."""
    r_pt = decompress_pubkey(PUBLIC_KEY_COMPRESSED)
    p_pt = decompress_pubkey(SIGNER_PUBLIC_KEY)
    px = p_pt[0]

    return {
        "today_bip340_single_sig": {
            "pubkey_encoding": "32-byte x-only P (even y implied)",
            "signature": "64 bytes: rx (32) || s (32)",
            "challenge": "e = tagged_hash('BIP0340/challenge', rx || px || m)",
            "signing": "s = k + e·d  with R = k·G (even y)",
            "verification": "s·G == R + e·P",
            "aranyn_story_as_bip340": (
                "Prover would publish (rx, s) where rx=x(R) is Block 1 coinbase x, "
                "message still claims k=d_manual is Block 1 key. "
                "Linear recovery: w = s - e·d after ECDLP for w or d."
            ),
            "why_not_used_in_2019_puzzle": (
                "Puzzle #110 relay and Aranyn DER are pre-Taproot; "
                "ECDSA r=x(R) is the natural 'trace [X]' hook."
            ),
        },
        "musig_threshold_contrast": {
            "musig2_idea": (
                "Multiple signers publish partial nonces; aggregated pubkey P_agg "
                "and single 64-byte signature. Linearity s = k_agg + e·d_agg."
            ),
            "aranyn_fit": (
                "Poor fit: Aranyn has one off-chain signer P and one on-chain anchor R. "
                "No multi-party nonce ceremony. MuSig would only matter if Block 1 key "
                "and signer key were meant to be co-signed — message says manual nonce, not multisig."
            ),
            "aggregation_vs_aranyn": (
                "Schnorr aggregation hides participants; Aranyn does opposite — "
                "expose link between hidden w (Block 1) and hidden d (signer) via algebra."
            ),
        },
        "deterministic_nonce": {
            "rfc6979_ecdsa": "Derive k from (d,m) — would break 'manual nonce = Block 1 key' story",
            "bip340_default": "Nonce derived from aux random + hash(key||m) — also not manual w",
            "aranyn_point": "Manual nonce is the puzzle: w is external, huge, and equals Block 1 ECDLP unknown",
        },
        "batch_verification": {
            "schnorr_benefit": "Verify many (R,s) pairs faster",
            "aranyn": "Single off-chain signature — irrelevant",
        },
    }


def render_md(data: dict) -> str:
    lines = [
        "# ECDSA vs Schnorr vs BIP340 — Aranyn analysis",
        "",
        "## 1. ECDSA verification (Aranyn)",
        f"- Point identity `w·G = s⁻¹(zG + rP)`: **{data['ecdsa']['point_check_ok']}**",
        f"- `r = x(R)` matches Block 1 pubkey: **{data['ecdsa']['r_equals_x_block1']}**",
        f"- Linear form: `{data['ecdsa']['linear_form']}`",
        "",
        "## 2. Forced Schnorr / BIP340 on published (r,s)",
        f"- Vanilla `s·G == R + e·P`: **{data['forced_schnorr']['forced_vanilla']['ok']}** (e={data['forced_schnorr']['vanilla_e_from_hash']})",
        f"- BIP340 `s·G == R + e·P`: **{data['forced_schnorr']['forced_bip340']['ok']}** (e={data['forced_schnorr']['bip340_e_from_hash']})",
        "- Published `s` is ECDSA — cannot verify as Schnorr without different s.",
        "",
        "## 3. Nonce-reuse & known-w attacks",
        f"- ECDSA reuse recovers k,d: **{data['nonce_reuse']['ecdsa_nonce_reuse']['k_match']}** / **{data['nonce_reuse']['ecdsa_nonce_reuse']['d_match']}**",
        f"- Schnorr reuse recovers k,d: **{data['nonce_reuse']['schnorr_nonce_reuse']['d_match']}** / **{data['nonce_reuse']['schnorr_nonce_reuse']['k_match']}**",
        f"- Aranyn known-w roundtrip (demo): **{data['nonce_reuse']['aranyn_known_w']['roundtrip_ok']}**",
        "",
        "## 4. e = H(R || P || m) consistency",
        f"- Vanilla e: `{data['e_consistency']['vanilla_e']}`",
        f"- BIP340 e: `{data['e_consistency']['bip340_e']}`",
        f"- {data['e_consistency']['r_is_not_hash']}",
        "",
        "## 5. Modern BIP340 / MuSig contrast",
        f"- {data['modern']['today_bip340_single_sig']['why_not_used_in_2019_puzzle']}",
        f"- MuSig: {data['modern']['musig_threshold_contrast']['aranyn_fit']}",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    report = {
        "ecdsa": verify_ecdsa_aranyn(),
        "forced_schnorr": forced_schnorr_checks(),
        "same_keys_both_schemes": same_keys_both_schemes(),
        "nonce_reuse": synthetic_nonce_reuse_walkthrough(),
        "e_consistency": e_consistency_analysis(),
        "modern": modern_rewrite_comparison(),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(OUT_MD.read_text())
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
