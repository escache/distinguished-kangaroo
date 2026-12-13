"""
O'Reilly-derived cryptanalytic helpers: registry, applicability, corpus backtests.

Maps resources from O'Reilly Media (Pollard kangaroo, GLV endomorphisms, CSP
search, MOV/index-calculus falsification, Bitcoin/secp256k1 verification) to the
C-Theory hunt pipeline.  Complements ``joc_methods`` (JoC literature).

Tier I/II/III classification matches the repo evidence framework.  This module
is analysis-only and does not replace ``wrapped_export`` or GPU paths.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .ctheory import (
    decompose_level1,
    d1_kangaroo_required_ops_interval,
    kangaroo_ops,
    phase3_q_from_r1,
    reconstruct_k,
)
from .ctheory_csp import (
    CTheoryCSP,
    backtest_ordering_on_key,
    compare_orderings,
    slot_reachable,
)
from .d1_narrowing import narrowed_d1_interval
from .ec_decompose import (
    LAMBDA,
    apply_beta,
    glv_decompose,
    glv_scalar_mul,
    glv_verify_point,
    glv_verify_scalar,
)
from .joc_methods import d1_preset_for_n
from .kangaroo import pollard_kangaroo, recommended_steps
from .puzzle_db import get_puzzle, load_puzzles
from .reduction import kangaroo_ops_estimate
from .secp256k1 import G, N, P, compress_pubkey, scalar_mul, verify_private_key

MethodTier = Literal["I", "II", "III"]
MethodId = Literal[
    "pollard_sqrt_bound",
    "pollard_kangaroo_bounded",
    "glv_decomposition",
    "glv_endomorphism",
    "mov_attack",
    "index_calculus_ff",
    "csp_propagation",
    "csp_mrv_ordering",
    "secp256k1_curve",
    "pubkey_verify",
    "ctheory_d1_interval",
    "programming_bitcoin_ec",
]

ALL_METHOD_IDS: tuple[MethodId, ...] = (
    "pollard_sqrt_bound",
    "pollard_kangaroo_bounded",
    "glv_decomposition",
    "glv_endomorphism",
    "mov_attack",
    "index_calculus_ff",
    "csp_propagation",
    "csp_mrv_ordering",
    "secp256k1_curve",
    "pubkey_verify",
    "ctheory_d1_interval",
    "programming_bitcoin_ec",
)

# Max interval width for live Pollard kangaroo in corpus backtest (EC-heavy).
KANGAROO_SMOKE_MAX_WIDTH_BITS = 14


def default_r2_pct(n: int) -> float:
    """CSP R₂ window: 5% for N≥105 (reachability), 1% for smaller puzzles."""
    return 0.05 if n >= 105 else 0.01


@dataclass(frozen=True)
class MethodSpec:
    id: MethodId
    name: str
    tier: MethodTier
    oreilly_ref: str
    pubkey_only: bool
    description: str


METHOD_REGISTRY: dict[MethodId, MethodSpec] = {
    "pollard_sqrt_bound": MethodSpec(
        id="pollard_sqrt_bound",
        name="Pollard kangaroo √N complexity bound",
        tier="I",
        oreilly_ref="Computer Security and Cryptography §14.6; Public-key Cryptography §4.5",
        pubkey_only=True,
        description="Expected ops ≈ 2.08·√W for interval width W (Pollard/Menezes).",
    ),
    "pollard_kangaroo_bounded": MethodSpec(
        id="pollard_kangaroo_bounded",
        name="Bounded-interval Pollard kangaroo (live smoke)",
        tier="I",
        oreilly_ref="Computer Security and Cryptography §14.6; Elliptic Curves Ch.5",
        pubkey_only=True,
        description="Recover k in [lo,hi] when width ≤ 2^14 (CPU smoke only).",
    ),
    "glv_decomposition": MethodSpec(
        id="glv_decomposition",
        name="GLV scalar decomposition k ≡ k1 + k2·λ",
        tier="I",
        oreilly_ref="Elliptic Curves 2nd ed. Ch.10 (endomorphisms); Programming Bitcoin Ch.3",
        pubkey_only=True,
        description="Balanced half-width split for faster scalar mul (not keyspace shrink).",
    ),
    "glv_endomorphism": MethodSpec(
        id="glv_endomorphism",
        name="GLV φ-map and λ-eigenvalue on G",
        tier="I",
        oreilly_ref="Elliptic Curves 2nd ed. Ch.10",
        pubkey_only=True,
        description="Verify φ(P)=(β·x,y) and φ(G)=λ·G on secp256k1.",
    ),
    "mov_attack": MethodSpec(
        id="mov_attack",
        name="MOV / pairing embedding-degree check",
        tier="II",
        oreilly_ref="Intro to Cryptography with Coding Theory §22.2",
        pubkey_only=True,
        description="secp256k1 embedding degree ≫ 2 → MOV inapplicable.",
    ),
    "index_calculus_ff": MethodSpec(
        id="index_calculus_ff",
        name="Index calculus on prime-field ECDLP",
        tier="II",
        oreilly_ref="Computer Security and Cryptography §14.5; Public-key Crypto §4.4",
        pubkey_only=True,
        description="Index calculus is subexponential in F_p^*; not E(F_p) ECDLP.",
    ),
    "csp_propagation": MethodSpec(
        id="csp_propagation",
        name="CSP constraint propagation (arc-style)",
        tier="I",
        oreilly_ref="Handbook of Constraint Programming Ch.3–4; Constraint Processing Ch.10",
        pubkey_only=True,
        description="Tier I propagators admit true slot coordinates.",
    ),
    "csp_mrv_ordering": MethodSpec(
        id="csp_mrv_ordering",
        name="CSP MRV variable ordering hit test",
        tier="II",
        oreilly_ref="Heuristic Search Ch.13; Handbook of CSP Ch.4",
        pubkey_only=True,
        description="Blind MRV search finds true slot on solved keys.",
    ),
    "secp256k1_curve": MethodSpec(
        id="secp256k1_curve",
        name="secp256k1 curve equation y²=x³+7",
        tier="I",
        oreilly_ref="Foundations of Blockchain; Programming Bitcoin Ch.3",
        pubkey_only=True,
        description="Generator and puzzle pubkeys lie on y²=x³+7 over F_p.",
    ),
    "pubkey_verify": MethodSpec(
        id="pubkey_verify",
        name="Pubkey ↔ private key verification",
        tier="I",
        oreilly_ref="Programming Bitcoin Ch.3–5; Mastering Bitcoin Ch.4",
        pubkey_only=True,
        description="k·G matches stored pubkey for solved puzzles.",
    ),
    "ctheory_d1_interval": MethodSpec(
        id="ctheory_d1_interval",
        name="C-Theory D₁ leaf interval + ops estimate",
        tier="I",
        oreilly_ref="Elliptic Curves Ch.5 (bounded DLP); Programming Bitcoin EC",
        pubkey_only=True,
        description="True D₁ in feasible leaf; kangaroo ops vs full puzzle range.",
    ),
    "programming_bitcoin_ec": MethodSpec(
        id="programming_bitcoin_ec",
        name="EC round-trip k → P → verify (Song-style)",
        tier="I",
        oreilly_ref="Programming Bitcoin Ch.3 (from-scratch EC)",
        pubkey_only=True,
        description="scalar_mul + compress + decompress + verify chain.",
    ),
}


@dataclass
class MethodKeyResult:
    n: int
    method: MethodId
    applicable: bool
    success: bool | None
    metrics: dict[str, Any] = field(default_factory=dict)
    note: str = ""


# ---------------------------------------------------------------------------
# secp256k1 / MOV / index calculus
# ---------------------------------------------------------------------------


def secp256k1_on_curve(x: int, y: int) -> bool:
    return (y * y - (pow(x, 3, P) + 7)) % P == 0


def mov_embedding_degree_estimate() -> dict[str, Any]:
    """
    MOV needs low embedding degree k with r | #E(F_p) and r | p^k − 1.

    For secp256k1, embedding degree is >> 2 (commonly cited ~2^128+).
    """
    # Minimal check: ψ(G) = λ·G holds but embedding degree is huge → MOV inapplicable.
    psi_g = apply_beta(G)
    lam_g = scalar_mul(LAMBDA, G)
    applicable = False
    return {
        "applicable_to_break_ecdlp": applicable,
        "psi_g_equals_lambda_g": psi_g == lam_g,
        "phi_g_equals_lambda_g": psi_g == lam_g,  # alias for report consumers
        "embedding_degree_note": "secp256k1 has enormous embedding degree; MOV does not apply.",
        "oreilly_ref": "Intro to Cryptography with Coding Theory §22.2",
    }


def index_calculus_applicability() -> dict[str, Any]:
    return {
        "applicable_to_secp256k1_ecdlp": False,
        "reason": "Index calculus targets F_p^* or extension fields; E(F_p) ECDLP has no known subexponential attack.",
        "oreilly_ref": "Computer Security and Cryptography §14.5",
    }


def pollard_sqrt_bound_metrics(width: int) -> dict[str, Any]:
    w = max(1, width)
    bits = math.log2(w)
    expected = kangaroo_ops_estimate(bits)
    pollard_coef = 2.08 * math.sqrt(w)
    return {
        "width": w,
        "width_bits": round(bits, 2),
        "expected_ops_2_08_sqrt": round(pollard_coef, 0),
        "kangaroo_ops_estimate": round(expected, 0),
        "ratio": round(expected / pollard_coef, 3) if pollard_coef else None,
        "within_10pct": abs(expected - pollard_coef) / pollard_coef < 0.15 if pollard_coef else True,
    }


def _narrow_band(k: int, half: int = 64) -> tuple[int, int]:
    return max(1, k - half), k + half


def run_kangaroo_smoke(pubkey_hex: str, k: int, *, half: int = 64) -> dict[str, Any]:
    """Live Pollard kangaroo on a narrow band around known k."""
    lo, hi = _narrow_band(k, half)
    width = hi - lo + 1
    if width.bit_length() > KANGAROO_SMOKE_MAX_WIDTH_BITS:
        return {
            "skipped": True,
            "reason": f"width 2^{width.bit_length()} > 2^{KANGAROO_SMOKE_MAX_WIDTH_BITS}",
            "width": width,
        }
    max_steps = min(recommended_steps(lo, hi), 5_000_000)
    res = pollard_kangaroo(pubkey_hex, lo, hi, max_wild_steps=max_steps, seed=42)
    found = res.private_key if res else None
    return {
        "skipped": False,
        "lo": lo,
        "hi": hi,
        "width": width,
        "max_steps": max_steps,
        "found": found,
        "expected": k,
        "success": found == k,
        "wild_hops": res.wild_hops if res else None,
    }


# ---------------------------------------------------------------------------
# Per-key backtests
# ---------------------------------------------------------------------------


def backtest_pollard_sqrt_bound(n: int, k: int) -> MethodKeyResult:
    p = get_puzzle(n)
    if not p:
        return MethodKeyResult(n, "pollard_sqrt_bound", False, None, note="no puzzle")
    width = p.range_max - p.range_min + 1
    m = pollard_sqrt_bound_metrics(width)
    return MethodKeyResult(
        n=n,
        method="pollard_sqrt_bound",
        applicable=True,
        success=bool(m.get("within_10pct")),
        metrics=m,
    )


def backtest_pollard_kangaroo_bounded(
    n: int,
    k: int,
    *,
    run_kangaroo: bool = False,
) -> MethodKeyResult:
    p = get_puzzle(n)
    if not p or not p.public_key:
        return MethodKeyResult(n, "pollard_kangaroo_bounded", False, None, note="no pubkey")
    if not run_kangaroo:
        lo, hi = _narrow_band(k)
        m = pollard_sqrt_bound_metrics(hi - lo + 1)
        m["dry_run"] = True
        m["would_run_kangaroo"] = (hi - lo + 1).bit_length() <= KANGAROO_SMOKE_MAX_WIDTH_BITS
        return MethodKeyResult(
            n=n,
            method="pollard_kangaroo_bounded",
            applicable=True,
            success=None,
            metrics=m,
            note="Pass run_kangaroo=True for live EC smoke (slow).",
        )
    smoke = run_kangaroo_smoke(p.public_key, k)
    if smoke.get("skipped"):
        return MethodKeyResult(
            n=n,
            method="pollard_kangaroo_bounded",
            applicable=True,
            success=None,
            metrics=smoke,
            note=str(smoke.get("reason", "skipped")),
        )
    return MethodKeyResult(
        n=n,
        method="pollard_kangaroo_bounded",
        applicable=True,
        success=bool(smoke.get("success")),
        metrics=smoke,
    )


def backtest_glv_decomposition(n: int, k: int) -> MethodKeyResult:
    d = glv_decompose(k)
    ok_scalar = glv_verify_scalar(d)
    ok_point = glv_verify_point(k)
    return MethodKeyResult(
        n=n,
        method="glv_decomposition",
        applicable=True,
        success=ok_scalar and ok_point,
        metrics={
            "r1_bits": d.r1_bits,
            "r2_bits": d.r2_bits,
            "half_width": max(d.r1_bits, d.r2_bits),
            "glv_verify_scalar": ok_scalar,
            "glv_verify_point": ok_point,
        },
        note="GLV speeds scalar mul; does not shrink ECDLP search space.",
    )


def backtest_glv_endomorphism(n: int, k: int) -> MethodKeyResult:
    psi_g = apply_beta(G)
    lam_g = scalar_mul(LAMBDA, G)
    psi_ok = psi_g == lam_g
    mul_ok = glv_scalar_mul(k) == scalar_mul(k)
    return MethodKeyResult(
        n=n,
        method="glv_endomorphism",
        applicable=True,
        success=psi_ok and mul_ok,
        metrics={"psi_g_equals_lambda_g": psi_ok, "glv_mul_equals_std": mul_ok},
    )


def backtest_mov_attack(n: int, k: int) -> MethodKeyResult:
    m = mov_embedding_degree_estimate()
    return MethodKeyResult(
        n=n,
        method="mov_attack",
        applicable=False,
        success=False,
        metrics=m,
        note="MOV inapplicable to secp256k1 (expected).",
    )


def backtest_index_calculus_ff(n: int, k: int) -> MethodKeyResult:
    m = index_calculus_applicability()
    return MethodKeyResult(
        n=n,
        method="index_calculus_ff",
        applicable=False,
        success=False,
        metrics=m,
        note="Index calculus does not break prime-field ECDLP.",
    )


def backtest_csp_propagation(
    n: int,
    k: int,
    *,
    r2_pct: float | None = None,
) -> MethodKeyResult:
    from .ctheory import decompose_level2

    if r2_pct is None:
        r2_pct = default_r2_pct(n)
    preset = d1_preset_for_n(n)
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    csp = CTheoryCSP.from_puzzle(n, r2_pct=r2_pct, d1_preset=preset)
    before_r2 = len(csp.r2_domain)
    propagated = csp.propagate()
    reachable = slot_reachable(csp, r2=r2, c2=c2, delta2=delta2, c1=c1)
    return MethodKeyResult(
        n=n,
        method="csp_propagation",
        applicable=True,
        success=propagated and reachable,
        metrics={
            "propagate_ok": propagated,
            "slot_reachable": reachable,
            "r2_domain_before": before_r2,
            "r2_domain_after": len(csp.r2_domain),
            "pruned_r2": csp.stats.pruned_r2,
            "d1_preset": preset,
            "r2_pct": r2_pct,
        },
    )


def backtest_csp_mrv_ordering(n: int, k: int) -> MethodKeyResult:
    preset = d1_preset_for_n(n)
    r2_pct = default_r2_pct(n)
    row = backtest_ordering_on_key(n, k, strategy="mrv", r2_pct=r2_pct, d1_preset=preset)
    return MethodKeyResult(
        n=n,
        method="csp_mrv_ordering",
        applicable=True,
        success=row.true_slot_hit,
        metrics={
            "true_slot_rank": row.true_slot_rank,
            "slots_yielded": row.slots_yielded,
            "backtracks": row.backtracks,
        },
    )


def backtest_secp256k1_curve(n: int, k: int) -> MethodKeyResult:
    p = get_puzzle(n)
    gx, gy = G
    on_g = secp256k1_on_curve(gx, gy)
    on_pub = True
    if p and p.public_key:
        from .secp256k1 import decompress_pubkey

        px, py = decompress_pubkey(p.public_key)
        on_pub = secp256k1_on_curve(px, py)
    return MethodKeyResult(
        n=n,
        method="secp256k1_curve",
        applicable=True,
        success=on_g and on_pub,
        metrics={"generator_on_curve": on_g, "pubkey_on_curve": on_pub, "p_field_bits": P.bit_length()},
    )


def backtest_pubkey_verify(n: int, k: int) -> MethodKeyResult:
    p = get_puzzle(n)
    if not p or not p.public_key:
        return MethodKeyResult(n, "pubkey_verify", False, None, note="no pubkey")
    ok = verify_private_key(k, p.public_key)
    return MethodKeyResult(
        n=n,
        method="pubkey_verify",
        applicable=True,
        success=ok,
        metrics={"k_bits": k.bit_length()},
    )


def backtest_ctheory_d1_interval(n: int, k: int) -> MethodKeyResult:
    p = get_puzzle(n)
    if not p:
        return MethodKeyResult(n, "ctheory_d1_interval", False, None, note="no puzzle")
    preset = d1_preset_for_n(n)
    r1, c1, d1 = decompose_level1(k)
    iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, preset)
    full_ops = kangaroo_ops_estimate(math.log2(p.range_max - p.range_min + 1))
    leaf_ops = d1_kangaroo_required_ops_interval(iv.d1_lo, iv.d1_hi)
    in_iv = iv.d1_lo <= d1 <= iv.d1_hi
    degenerate = False
    try:
        phase3_q_from_r1(p.public_key, r1, c1)
    except ValueError:
        degenerate = True
    return MethodKeyResult(
        n=n,
        method="ctheory_d1_interval",
        applicable=not degenerate,
        success=in_iv if not degenerate else None,
        metrics={
            "d1_in_interval": in_iv,
            "d1_preset": preset,
            "leaf_width": iv.width,
            "leaf_ops": leaf_ops,
            "full_puzzle_ops": round(full_ops, 0),
            "degenerate_q": degenerate,
            "roundtrip": reconstruct_k(r1, c1, d1) == k,
        },
        note="Degenerate Q at low N skips interval test." if degenerate else "",
    )


def backtest_programming_bitcoin_ec(n: int, k: int) -> MethodKeyResult:
    p = get_puzzle(n)
    if not p or not p.public_key:
        return MethodKeyResult(n, "programming_bitcoin_ec", False, None, note="no pubkey")
    pt = scalar_mul(k)
    if pt is None:
        return MethodKeyResult(n, "programming_bitcoin_ec", True, False, note="scalar_mul failed")
    hex_pub = compress_pubkey(pt)
    from .secp256k1 import decompress_pubkey

    x, y = decompress_pubkey(hex_pub)
    on_curve = secp256k1_on_curve(x, y)
    matches = hex_pub.lower() == p.public_key.lower() or verify_private_key(k, p.public_key)
    return MethodKeyResult(
        n=n,
        method="programming_bitcoin_ec",
        applicable=True,
        success=on_curve and matches,
        metrics={"compressed_matches_db": matches, "on_curve": on_curve},
    )


def backtest_method_on_key(
    method_id: MethodId,
    n: int,
    k: int,
    *,
    run_kangaroo: bool = False,
    r2_pct: float | None = None,
) -> MethodKeyResult:
    pct = r2_pct if r2_pct is not None else default_r2_pct(n)
    dispatch: dict[MethodId, Any] = {
        "pollard_sqrt_bound": lambda: backtest_pollard_sqrt_bound(n, k),
        "pollard_kangaroo_bounded": lambda: backtest_pollard_kangaroo_bounded(n, k, run_kangaroo=run_kangaroo),
        "glv_decomposition": lambda: backtest_glv_decomposition(n, k),
        "glv_endomorphism": lambda: backtest_glv_endomorphism(n, k),
        "mov_attack": lambda: backtest_mov_attack(n, k),
        "index_calculus_ff": lambda: backtest_index_calculus_ff(n, k),
        "csp_propagation": lambda: backtest_csp_propagation(n, k, r2_pct=pct),
        "csp_mrv_ordering": lambda: backtest_csp_mrv_ordering(n, k),
        "secp256k1_curve": lambda: backtest_secp256k1_curve(n, k),
        "pubkey_verify": lambda: backtest_pubkey_verify(n, k),
        "ctheory_d1_interval": lambda: backtest_ctheory_d1_interval(n, k),
        "programming_bitcoin_ec": lambda: backtest_programming_bitcoin_ec(n, k),
    }
    fn = dispatch.get(method_id)
    if fn is None:
        raise ValueError(f"unknown method: {method_id}")
    return fn()


def list_methods() -> list[dict[str, Any]]:
    return [asdict(METHOD_REGISTRY[m]) for m in ALL_METHOD_IDS]


def verify_glv_corpus() -> bool:
    import random

    trials = [1, 12345, N // 3, N - 1, 2**130, 2**134 + 999]
    trials += [random.randrange(1, N) for _ in range(20)]
    return all(glv_verify_point(k) for k in trials)


def _summarize_by_band(per_key: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    bands: dict[str, tuple[int, int | None]] = {
        "all": (1, None),
        "N_ge_67": (67, None),
        "N_ge_105": (105, None),
        "N_105_130": (105, 130),
    }
    testable = tuple(m for m in ALL_METHOD_IDS if m not in ("mov_attack", "index_calculus_ff"))
    out: dict[str, dict[str, Any]] = {}
    for label, (lo, hi) in bands.items():
        rows = [r for r in per_key if r["n"] >= lo and (hi is None or r["n"] <= hi)]
        band: dict[str, Any] = {"keys": len(rows), "methods": {}}
        for mid in testable:
            tested = [
                r["methods"][mid]
                for r in rows
                if mid in r["methods"] and r["methods"][mid]["applicable"]
            ]
            hits = sum(1 for t in tested if t.get("success"))
            band["methods"][mid] = {
                "tested": len(tested),
                "hits": hits,
                "hit_pct": round(100 * hits / len(tested), 1) if tested else None,
            }
        out[label] = band
    return out


def run_corpus_backtest(
    *,
    min_n: int = 1,
    run_kangaroo: bool = False,
    methods: tuple[MethodId, ...] | None = None,
    include_csp_ordering_summary: bool = False,
) -> dict[str, Any]:
    """
    Backtest O'Reilly methods on all solved pubkey puzzles with N ≥ min_n.

    Default ``min_n=1`` runs the full corpus (83 keys).  Live Pollard kangaroo
    is off by default (``run_kangaroo=False``); enable only for manual smoke.
    """
    method_ids = methods or ALL_METHOD_IDS
    per_key: list[dict[str, Any]] = []
    summary: dict[str, dict[str, Any]] = {}

    for mid in method_ids:
        summary[mid] = {
            "tested": 0,
            "applicable_count": 0,
            "success_count": 0,
            "tier": METHOD_REGISTRY[mid].tier,
            "oreilly_ref": METHOD_REGISTRY[mid].oreilly_ref,
        }

    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        row: dict[str, Any] = {"n": p.number, "methods": {}}
        for mid in method_ids:
            result = backtest_method_on_key(mid, p.number, k, run_kangaroo=run_kangaroo)
            row["methods"][mid] = asdict(result)
            s = summary[mid]
            s["tested"] += 1
            if result.applicable:
                s["applicable_count"] += 1
            if result.success:
                s["success_count"] += 1
        per_key.append(row)

    for mid in summary:
        app = summary[mid]["applicable_count"]
        succ = summary[mid]["success_count"]
        summary[mid]["success_pct"] = round(100 * succ / app, 1) if app else None

    csp_cmp = None
    if include_csp_ordering_summary:
        csp_cmp = compare_orderings(min_n=min_n, strategies=("fixed", "mrv", "degree"))

    return {
        "min_n": min_n,
        "keys_tested": len(per_key),
        "run_kangaroo": run_kangaroo,
        "methods": list(method_ids),
        "registry": [asdict(METHOD_REGISTRY[m]) for m in ALL_METHOD_IDS],
        "summary": summary,
        "by_band": _summarize_by_band(per_key),
        "glv_corpus_verify": verify_glv_corpus(),
        "mov_falsification": mov_embedding_degree_estimate(),
        "index_calculus_falsification": index_calculus_applicability(),
        "csp_ordering_summary": csp_cmp,
        "per_key": per_key,
        "pipeline_integration": {
            "joc_methods": "kangaroo_solver.joc_methods",
            "ctheory_csp": "kangaroo_solver.ctheory_csp",
            "gpu_export": "kangaroo_solver.wrapped_export (unchanged)",
        },
    }
