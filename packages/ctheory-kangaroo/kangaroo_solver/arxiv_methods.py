"""
arXiv / ePrint cryptanalytic methods: registry and synthetic backtests.

Maps recent ECDSA misuse literature to testable helpers.  Complements
``joc_methods`` and ``oreilly_methods``.  Most methods here require **two or
more signatures** and are not applicable to pubkey-only puzzle hunt — synthetic
roundtrips validate the algebra only.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .block1 import MESSAGE, R, S, SIGNER_PUBLIC_KEY, Z
from .ecdsa_affine_nonce import (
    ECDSASignature,
    brute_affine_coefficients,
    message_hash,
    recover_private_key_affine,
    recover_private_key_nonce_reuse,
    sign_affine_pair,
    sign_with_nonce,
    synthetic_roundtrip,
)
from .secp256k1 import N, compress_pubkey, scalar_mul, verify_private_key

MethodTier = Literal["I", "II", "III"]
MethodId = Literal[
    "affine_nonce_recovery",
    "affine_nonce_counter",
    "affine_nonce_same_message",
    "nonce_reuse_recovery",
    "affine_nonce_bruteforce",
    "aranyn_single_sig",
]

ALL_METHOD_IDS: tuple[MethodId, ...] = (
    "affine_nonce_recovery",
    "affine_nonce_counter",
    "affine_nonce_same_message",
    "nonce_reuse_recovery",
    "affine_nonce_bruteforce",
    "aranyn_single_sig",
)

ARXIV_REF_AFFINE = "Gilchrist–Buchanan–Finlow-Bates, arXiv:2504.13737 (2025)"
ARXIV_REF_MACCHETTI = "Macchetti, ePrint 2023/305 (polynonce; 4+ sigs)"


@dataclass(frozen=True)
class MethodSpec:
    id: MethodId
    name: str
    tier: MethodTier
    arxiv_ref: str
    pubkey_only: bool
    min_signatures: int
    description: str


METHOD_REGISTRY: dict[MethodId, MethodSpec] = {
    "affine_nonce_recovery": MethodSpec(
        id="affine_nonce_recovery",
        name="Affine related nonces (closed form)",
        tier="III",
        arxiv_ref=ARXIV_REF_AFFINE,
        pubkey_only=False,
        min_signatures=2,
        description="k2=a·k1+b known → recover d from two sigs (eq. 15).",
    ),
    "affine_nonce_counter": MethodSpec(
        id="affine_nonce_counter",
        name="Affine counter nonces (a=1, b=1)",
        tier="III",
        arxiv_ref=ARXIV_REF_AFFINE,
        pubkey_only=False,
        min_signatures=2,
        description="Flawed PRNG k_{n+1}=k_n+1; paper appendix demo.",
    ),
    "affine_nonce_same_message": MethodSpec(
        id="affine_nonce_same_message",
        name="Affine nonces, identical message hash",
        tier="III",
        arxiv_ref=ARXIV_REF_AFFINE,
        pubkey_only=False,
        min_signatures=2,
        description="Recovery works even when z1=z2 (paper §4).",
    ),
    "nonce_reuse_recovery": MethodSpec(
        id="nonce_reuse_recovery",
        name="ECDSA nonce reuse (k1=k2)",
        tier="III",
        arxiv_ref=ARXIV_REF_AFFINE + "; Brengel–Rossow RAID 2018",
        pubkey_only=False,
        min_signatures=2,
        description="Classic attack when same r appears twice.",
    ),
    "affine_nonce_bruteforce": MethodSpec(
        id="affine_nonce_bruteforce",
        name="Brute-force small (a,b) coefficients",
        tier="II",
        arxiv_ref=ARXIV_REF_AFFINE + " §4.1",
        pubkey_only=False,
        min_signatures=2,
        description="Search |a|,|b|≤8 when relation unknown.",
    ),
    "aranyn_single_sig": MethodSpec(
        id="aranyn_single_sig",
        name="Aranyn Block 1 single-signature applicability",
        tier="III",
        arxiv_ref=ARXIV_REF_AFFINE + "; output/arxiv_crypto_methods.json",
        pubkey_only=False,
        min_signatures=1,
        description="Affine attack needs ≥2 sigs; Aranyn has one.",
    ),
}


@dataclass
class MethodTestResult:
    method: MethodId
    applicable: bool
    success: bool | None
    metrics: dict[str, Any] = field(default_factory=dict)
    note: str = ""


def list_methods() -> list[dict[str, Any]]:
    return [asdict(METHOD_REGISTRY[m]) for m in ALL_METHOD_IDS]


def backtest_affine_nonce_recovery() -> MethodTestResult:
    """General affine relation roundtrip (paper Listing 2–3)."""
    priv = 0xDEADBEEF_CAFEBABE
    k1 = 34346754854893457289357283057230582930523052375835723057 % N
    a, b = 2, 7
    row = synthetic_roundtrip(priv, a=a, b=b, k1=k1, same_message=False)
    return MethodTestResult(
        method="affine_nonce_recovery",
        applicable=True,
        success=bool(row["success"]),
        metrics=row,
    )


def backtest_affine_nonce_counter() -> MethodTestResult:
    """Counter nonces k2 = k1 + 1 (paper §4 example)."""
    priv = 0x123456789ABCDEF0
    k1 = 900_000_007
    row = synthetic_roundtrip(priv, a=1, b=1, k1=k1, same_message=False)
    return MethodTestResult(
        method="affine_nonce_counter",
        applicable=True,
        success=bool(row["success"]),
        metrics=row,
    )


def backtest_affine_nonce_same_message() -> MethodTestResult:
    """Two sigs over the same message with affinely related nonces."""
    priv = 0xA5A5A5A5_5A5A5A5A
    k1 = 42_000_001
    row = synthetic_roundtrip(priv, a=1, b=1, k1=k1, same_message=True)
    return MethodTestResult(
        method="affine_nonce_same_message",
        applicable=True,
        success=bool(row["success"]),
        metrics=row,
    )


def backtest_nonce_reuse_recovery() -> MethodTestResult:
    priv = 0xF00D_BA11_2026
    k = 555_555_555
    m1 = b"message one"
    m2 = b"message two"
    sig1 = sign_with_nonce(priv, message_hash(m1), k)
    sig2 = sign_with_nonce(priv, message_hash(m2), k)
    result = recover_private_key_nonce_reuse(sig1, sig2)
    ok = result is not None and result[0] == priv % N
    return MethodTestResult(
        method="nonce_reuse_recovery",
        applicable=True,
        success=ok,
        metrics={
            "recovered_priv": result[0] if result else None,
            "recovered_k": result[1] if result else None,
            "same_r": sig1.r == sig2.r,
        },
    )


def backtest_affine_nonce_bruteforce() -> MethodTestResult:
    priv = 0x13579BDF_2468ACE0
    a_true, b_true = 3, -2
    k1 = 77_777_777
    sig1, sig2, _ = sign_affine_pair(
        priv, k1, a=a_true, b=b_true,
        message1=b"brute test A", message2=b"brute test B",
    )
    pub = compress_pubkey(scalar_mul(priv))
    hits = brute_affine_coefficients(sig1, sig2, pub, a_range=range(-8, 9), b_range=range(-8, 9))
    found = any(h["a"] == a_true and h["b"] == b_true for h in hits)
    return MethodTestResult(
        method="affine_nonce_bruteforce",
        applicable=True,
        success=found and len(hits) >= 1,
        metrics={"true_a": a_true, "true_b": b_true, "hits": hits},
    )


def backtest_aranyn_single_sig() -> MethodTestResult:
    """Document that Block 1 / Aranyn cannot use affine-nonce attack."""
    sig = ECDSASignature(z=Z, r=R, s=S)
    return MethodTestResult(
        method="aranyn_single_sig",
        applicable=False,
        success=False,
        metrics={
            "signatures_available": 1,
            "signer_pubkey": SIGNER_PUBLIC_KEY,
            "message_len": len(MESSAGE),
            "affine_attack_min_sigs": 2,
        },
        note="Single published Aranyn signature — affine attack inapplicable.",
    )


_DISPATCH: dict[MethodId, Any] = {
    "affine_nonce_recovery": backtest_affine_nonce_recovery,
    "affine_nonce_counter": backtest_affine_nonce_counter,
    "affine_nonce_same_message": backtest_affine_nonce_same_message,
    "nonce_reuse_recovery": backtest_nonce_reuse_recovery,
    "affine_nonce_bruteforce": backtest_affine_nonce_bruteforce,
    "aranyn_single_sig": backtest_aranyn_single_sig,
}


def backtest_method(method_id: MethodId) -> MethodTestResult:
    fn = _DISPATCH.get(method_id)
    if fn is None:
        raise ValueError(f"unknown method: {method_id}")
    return fn()


def run_synthetic_backtest(
    methods: tuple[MethodId, ...] | None = None,
) -> dict[str, Any]:
    """Run all arXiv-method synthetic tests (no puzzle corpus — needs signatures)."""
    method_ids = methods or ALL_METHOD_IDS
    results: list[dict[str, Any]] = []
    summary: dict[str, dict[str, Any]] = {}

    for mid in method_ids:
        r = backtest_method(mid)
        results.append(asdict(r))
        summary[mid] = {
            "applicable": r.applicable,
            "success": r.success,
            "tier": METHOD_REGISTRY[mid].tier,
            "arxiv_ref": METHOD_REGISTRY[mid].arxiv_ref,
            "min_signatures": METHOD_REGISTRY[mid].min_signatures,
        }

    successes = sum(1 for r in results if r["success"] is True)
    applicable = sum(1 for r in results if r["applicable"])

    return {
        "test_type": "synthetic",
        "methods": list(method_ids),
        "registry": [asdict(METHOD_REGISTRY[m]) for m in ALL_METHOD_IDS],
        "summary": summary,
        "success_count": successes,
        "applicable_count": applicable,
        "results": results,
        "puzzle_hunt_note": (
            "Pubkey-only puzzle hunt has no ECDSA signature pairs; "
            "these methods validate ECDSA misuse algebra only."
        ),
        "related_literature": {
            "affine_nonce": ARXIV_REF_AFFINE,
            "polynonce_4plus": ARXIV_REF_MACCHETTI,
        },
    }
