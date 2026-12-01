"""
JoC-derived cryptanalytic methods: registry, applicability, corpus backtests.

Maps literature from *Journal of Cryptology* (and related ePrints) to the
C-Theory hunt pipeline.  Methods are classified Tier I/II/III per repo
evidence framework:

  Tier I — proven arithmetic / interval feasibility (always applicable)
  Tier II — heuristic structure (applicable with caveats)
  Tier III — requires oracles / leakage / extra data beyond pubkey-only hunt

This module is **analysis-only**; it does not replace ``wrapped_export`` or GPU
paths.  Use ``run_corpus_backtest()`` to validate methods on solved puzzle keys
before changing production ordering or slot budgets.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .ctheory import (
    decompose_level1,
    decompose_level2,
    d1_kangaroo_required_ops,
    d1_kangaroo_required_ops_interval,
    kangaroo_ops,
    reconstruct_k,
)
from .ctheory_csp import (
    CTheoryCSP,
    analyze_reencoding_corpus,
    slot_reachable,
)
from .d1_narrowing import D1NarrowPreset, narrowed_d1_interval
from .puzzle_db import PuzzleTarget, get_puzzle, load_puzzles
from .reduction import kangaroo_ops_estimate
from .research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    strategic_delta2_hints,
)
from .wrapped_export import tier_r2_pct

MethodTier = Literal["I", "II", "III"]
MethodId = Literal[
    "interval_dlog",
    "csp_slot",
    "hunt_pipeline",
    "ddl_bounds",
    "ec_hnp_synthetic",
    "reencoding_audit",
    "cover_attack",
    "extension_field_ic",
    "genus_isogeny",
]

ALL_METHOD_IDS: tuple[MethodId, ...] = (
    "interval_dlog",
    "csp_slot",
    "hunt_pipeline",
    "ddl_bounds",
    "ec_hnp_synthetic",
    "reencoding_audit",
    "cover_attack",
    "extension_field_ic",
    "genus_isogeny",
)


@dataclass(frozen=True)
class MethodSpec:
    """Metadata for one JoC-linked method."""

    id: MethodId
    name: str
    tier: MethodTier
    joc_ref: str
    requires_oracle: bool
    pubkey_only: bool
    description: str


METHOD_REGISTRY: dict[MethodId, MethodSpec] = {
    "interval_dlog": MethodSpec(
        id="interval_dlog",
        name="Bounded-interval Pollard kangaroo",
        tier="I",
        joc_ref="Pollard, J. Cryptol. 13(4), 2000; Galbraith–Pollard–Ruprai, Math. Comp. 2013",
        requires_oracle=False,
        pubkey_only=True,
        description=(
            "Phase-3 D₁ kangaroo on narrowed interval vs full puzzle range. "
            "Measures ops savings from C-Theory decomposition."
        ),
    ),
    "csp_slot": MethodSpec(
        id="csp_slot",
        name="C-Theory CSP interval feasibility",
        tier="I",
        joc_ref="CSP layer (ctheory_csp.py); interval DLog via phase2/d1_narrowing",
        requires_oracle=False,
        pubkey_only=True,
        description=(
            "Tier I propagators admit true (R₂,C₂,Δ₂,C₁) and yield a non-empty D₁ leaf."
        ),
    ),
    "hunt_pipeline": MethodSpec(
        id="hunt_pipeline",
        name="Blind hunt planner hit test",
        tier="II",
        joc_ref="research.py planner; FUSED R₂ / Δ₂ hints",
        requires_oracle=False,
        pubkey_only=True,
        description=(
            "Would build_research_jobs + strategic_delta2_hints include the true slot?"
        ),
    ),
    "ddl_bounds": MethodSpec(
        id="ddl_bounds",
        name="Distributed discrete log error bounds",
        tier="III",
        joc_ref="Dinur–Keller–Klein, J. Cryptol. 33(3), 2020 (ePrint 2018/731)",
        requires_oracle=True,
        pubkey_only=False,
        description=(
            "DDL needs two non-communicating oracles on g^x and g^{x+b}. "
            "Models error δ = O(M/T²) for small offset b ∈ [−M, M]."
        ),
    ),
    "ec_hnp_synthetic": MethodSpec(
        id="ec_hnp_synthetic",
        name="EC-HNP synthetic bit-leak oracle",
        tier="III",
        joc_ref="Xu–Sarkar–Wang–Hu, J. Cryptol. 39(2), 2026 (ePrint 2022/1239)",
        requires_oracle=True,
        pubkey_only=False,
        description=(
            "Simulates partial x-coordinate leakage on synthetic known keys. "
            "Reports MSB bits required to narrow interval below kangaroo tractability."
        ),
    ),
    "reencoding_audit": MethodSpec(
        id="reencoding_audit",
        name="Remainder re-encoding entropy audit",
        tier="I",
        joc_ref="analyze_deeper_decomposition_limits.py; ctheory_csp.reencode_remainder",
        requires_oracle=False,
        pubkey_only=True,
        description=(
            "Bijective re-encoding never shrinks parent search range at hunt scale."
        ),
    ),
    "cover_attack": MethodSpec(
        id="cover_attack",
        name="Cover attack on EC over cubic extensions",
        tier="II",
        joc_ref="Song Tian, J. Cryptol. 36(4), 2023; genus-3 isogeny, J. Cryptol. 34(3), 2021",
        requires_oracle=False,
        pubkey_only=True,
        description="Requires E(F_q³); secp256k1 is prime-field E(F_p) — not applicable.",
    ),
    "extension_field_ic": MethodSpec(
        id="extension_field_ic",
        name="Index calculus on extension-field EC",
        tier="II",
        joc_ref="Gaudry–Diem; Vitse–Vitse, J. Cryptol. (extension fields)",
        requires_oracle=False,
        pubkey_only=True,
        description="Subexponential only for E(F_{p^n}), n small — not secp256k1.",
    ),
    "genus_isogeny": MethodSpec(
        id="genus_isogeny",
        name="Genus ≥2 / isogeny DLP transfer",
        tier="II",
        joc_ref="Galbraith–Petit–Silva, J. Cryptol. 33(1), 2020; Song Tian 34(3)",
        requires_oracle=False,
        pubkey_only=True,
        description="Requires higher-genus Jacobian or supersingular isogeny structure.",
    ),
}


# ---------------------------------------------------------------------------
# Applicability (secp256k1 / puzzle hunt setting)
# ---------------------------------------------------------------------------


def applicability_secp256k1(method_id: MethodId) -> dict[str, Any]:
    """Whether a JoC method applies to blind secp256k1 puzzle hunt."""
    spec = METHOD_REGISTRY[method_id]
    if method_id in ("cover_attack", "extension_field_ic", "genus_isogeny"):
        reasons = {
            "cover_attack": "Curve is E(F_p), not E(F_{q³}); no cubic extension cover.",
            "extension_field_ic": "secp256k1 is defined over prime field F_p, not F_{p^n}.",
            "genus_isogeny": "secp256k1 is genus-1; no usable (ℓ,ℓ,ℓ) Jacobian quotient.",
        }
        return {
            "method": method_id,
            "applicable": False,
            "tier": spec.tier,
            "pubkey_only": spec.pubkey_only,
            "reason": reasons[method_id],
        }
    if method_id == "ddl_bounds":
        return {
            "method": method_id,
            "applicable": False,
            "tier": spec.tier,
            "pubkey_only": False,
            "reason": "Needs paired oracles on g^x and g^{x+b}; blind hunt has one pubkey.",
        }
    if method_id == "ec_hnp_synthetic":
        return {
            "method": method_id,
            "applicable": False,
            "tier": spec.tier,
            "pubkey_only": False,
            "reason": (
                "Puzzle addresses are pubkey-only; HNP needs partial scalar/x leaks. "
                "Synthetic backtest measures hypothetical oracle benefit only."
            ),
        }
    return {
        "method": method_id,
        "applicable": True,
        "tier": spec.tier,
        "pubkey_only": spec.pubkey_only,
        "reason": spec.description,
    }


def list_methods(*, tier: MethodTier | None = None) -> list[dict[str, Any]]:
    """Return registry entries with applicability for secp256k1."""
    out: list[dict[str, Any]] = []
    for mid in ALL_METHOD_IDS:
        spec = METHOD_REGISTRY[mid]
        if tier is not None and spec.tier != tier:
            continue
        row = asdict(spec)
        row.update(applicability_secp256k1(mid))
        out.append(row)
    return out


# ---------------------------------------------------------------------------
# Dinur–Keller–Klein distributed DLog bounds
# ---------------------------------------------------------------------------


def ddl_error_probability(m: int, t: int) -> float:
    """Heuristic DDL error probability δ ≈ M/T² (Dinur et al., JoC 33(3))."""
    if t <= 0:
        return 1.0
    return min(1.0, m / (t * t))


def ddl_interval_dlog_feasible(
    interval_len: int,
    *,
    time_budget: int,
    target_error: float = 0.01,
) -> dict[str, Any]:
    """
    Can DDL-style interval DLog beat √R in time T?

    Lower bound: δ = Ω(M/T²) implies interval DLog of length R needs T = o(√R)
    for constant error — not achievable generically on secp256k1 today.
    """
    m = max(1, interval_len)
    t = max(1, time_budget)
    err = ddl_error_probability(m, t)
    sqrt_r = math.sqrt(m)
    beats_sqrt = t < sqrt_r and err <= target_error
    return {
        "interval_len": m,
        "interval_bits": round(math.log2(m), 2),
        "time_budget": t,
        "error_estimate": round(err, 6),
        "sqrt_interval": round(sqrt_r, 1),
        "beats_sqrt_at_target_error": beats_sqrt,
        "note": (
            "DDL needs two oracles; this models error only. "
            "Generic interval DLog remains O(√R) kangaroo."
        ),
    }


# ---------------------------------------------------------------------------
# EC-HNP synthetic oracle (known-key backtest)
# ---------------------------------------------------------------------------


def hnp_interval_from_msb_leak(k: int, n_bits: int, leaked_msb: int) -> tuple[int, int]:
    """
    Interval [lo, hi] consistent with k having ``leaked_msb`` high bits fixed
    in an n-bit puzzle range [2^{n-1}, 2^n − 1].
    """
    lo_range = 1 << (n_bits - 1)
    hi_range = (1 << n_bits) - 1
    shift = max(0, n_bits - leaked_msb)
    mask = ((1 << leaked_msb) - 1) << shift if leaked_msb > 0 else 0
    prefix = k & mask
    iv_lo = max(lo_range, prefix)
    iv_hi = min(hi_range, prefix | ((1 << shift) - 1))
    return iv_lo, iv_hi


def ec_hnp_bits_to_tractable(
    k: int,
    n_bits: int,
    *,
    tractable_ops: float = 2**40,
) -> dict[str, Any]:
    """
    Minimum leaked MSB bits so narrowed interval kangaroo ≤ tractable_ops.

    Synthetic oracle only — measures what leakage would be needed, not available
    from pubkey alone.
    """
    lo_range = 1 << (n_bits - 1)
    full_width = hi_range = (1 << n_bits) - 1
    full_ops = kangaroo_ops_estimate(math.log2(full_width - lo_range + 1))

    bits_needed: int | None = None
    for leaked in range(1, n_bits):
        iv_lo, iv_hi = hnp_interval_from_msb_leak(k, n_bits, leaked)
        width = iv_hi - iv_lo + 1
        if width <= 0:
            continue
        ops = kangaroo_ops_estimate(math.log2(width))
        if ops <= tractable_ops:
            bits_needed = leaked
            break

    return {
        "n_bits": n_bits,
        "full_range_ops": round(full_ops, 0),
        "tractable_ops": tractable_ops,
        "msb_bits_needed": bits_needed,
        "msb_fraction_needed": round(bits_needed / n_bits, 4) if bits_needed else None,
        "pubkey_only": False,
        "note": "Synthetic leak on known k; puzzle hunt has no such oracle.",
    }


def d1_preset_for_n(n: int, override: D1NarrowPreset | None = None) -> D1NarrowPreset:
    """``high_n_minmax`` is calibrated for N≥105; lower tiers use ``full``."""
    if override is not None:
        return override
    return "high_n_minmax" if n >= 105 else "full"


# ---------------------------------------------------------------------------
# Per-key backtest results
# ---------------------------------------------------------------------------


@dataclass
class MethodKeyResult:
    n: int
    method: MethodId
    applicable: bool
    success: bool | None
    metrics: dict[str, Any] = field(default_factory=dict)
    note: str = ""


def _puzzle_key(p: PuzzleTarget) -> int:
    assert p.private_key
    return int(p.private_key, 16)


def backtest_interval_dlog(
    n: int,
    k: int,
    *,
    d1_preset: D1NarrowPreset | None = None,
) -> MethodKeyResult:
    """Compare full-puzzle vs C-Theory D₁-leaf kangaroo ops on known key."""
    p = get_puzzle(n)
    if not p:
        return MethodKeyResult(n, "interval_dlog", False, None, note="no puzzle")
    preset = d1_preset_for_n(n, d1_preset)
    r1, c1, d1 = decompose_level1(k)
    full_ops = kangaroo_ops_estimate(math.log2(p.range_max - p.range_min + 1))
    full_d1_ops = d1_kangaroo_required_ops(r1)
    iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, preset)
    narrow_ops = d1_kangaroo_required_ops_interval(iv.d1_lo, iv.d1_hi)
    d1_in_iv = iv.d1_lo <= d1 <= iv.d1_hi
    speedup = full_ops / narrow_ops if narrow_ops > 0 else 0.0
    return MethodKeyResult(
        n=n,
        method="interval_dlog",
        applicable=True,
        success=d1_in_iv,
        metrics={
            "full_puzzle_ops": round(full_ops, 0),
            "full_d1_ops": full_d1_ops,
            "narrow_d1_ops": narrow_ops,
            "d1_preset": preset,
            "d1_width": iv.width,
            "d1_in_interval": d1_in_iv,
            "ops_speedup_vs_full_puzzle": round(speedup, 2),
            "true_d1": d1,
            "d1_lo": iv.d1_lo,
            "d1_hi": iv.d1_hi,
        },
        note="Interval DLog via C-Theory D₁ leaf; Tier I arithmetic.",
    )


def backtest_csp_slot(
    n: int,
    k: int,
    *,
    r2_pct: float = 0.01,
    d1_preset: D1NarrowPreset | None = None,
) -> MethodKeyResult:
    """Oracle: does CSP admit true slot and yield non-empty D₁ leaf?"""
    preset = d1_preset_for_n(n, d1_preset)
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    csp = CTheoryCSP.from_puzzle(
        n,
        r2_pct=r2_pct,
        d1_preset=preset,
        order_strategy="fixed",
    )
    reachable = slot_reachable(csp, r2=r2, c2=c2, delta2=delta2, c1=c1)
    asg_r1 = csp.propagate_delta2(r2, c2, delta2)
    slot = None
    if asg_r1 is not None:
        from .ctheory_csp import CSPAssignment

        slot = csp.yield_slot(
            CSPAssignment(r2=r2, c2=c2, delta2=delta2, r1=asg_r1, c1=c1)
        )
    return MethodKeyResult(
        n=n,
        method="csp_slot",
        applicable=True,
        success=reachable and slot is not None,
        metrics={
            "slot_reachable": reachable,
            "slot_yielded": slot is not None,
            "d1_width": slot.width if slot else None,
        },
    )


def backtest_hunt_pipeline(
    n: int,
    k: int,
    *,
    tier: str = "focus",
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
) -> MethodKeyResult:
    """Blind planner: would research jobs + Δ₂ hints hit true slot?"""
    p = get_puzzle(n)
    if not p:
        return MethodKeyResult(n, "hunt_pipeline", False, None, note="no puzzle")
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    pct = tier_r2_pct(tier)  # type: ignore[arg-type]
    jobs = build_research_jobs(n, pct)
    job_hit = any(j[1] == r2 and j[2] == c2 for j in jobs)
    hints = strategic_delta2_hints(r2, c2, p.range_min, p.range_max, n)
    hint_rank = next((i for i, d in enumerate(hints) if d == delta2), None)
    hint_hit = hint_rank is not None and hint_rank < max_delta2
    c1_hit = c1 in c1_search_order(n)
    full_hit = job_hit and hint_hit and c1_hit
    return MethodKeyResult(
        n=n,
        method="hunt_pipeline",
        applicable=True,
        success=full_hit,
        metrics={
            "tier": tier,
            "r2_job_hit": job_hit,
            "delta2_hint_hit": hint_hit,
            "delta2_hint_rank": hint_rank,
            "c1_hit": c1_hit,
        },
    )


def backtest_ddl_bounds(n: int, k: int, *, time_budget: int = 2**30) -> MethodKeyResult:
    """Model DDL on D₁ sub-interval (synthetic paired-oracle scenario)."""
    p = get_puzzle(n)
    if not p:
        return MethodKeyResult(n, "ddl_bounds", False, None, note="no puzzle")
    r1, c1, _ = decompose_level1(k)
    iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, "high_n_minmax")
    model = ddl_interval_dlog_feasible(iv.width, time_budget=time_budget)
    return MethodKeyResult(
        n=n,
        method="ddl_bounds",
        applicable=False,
        success=None,
        metrics=model,
        note="Not applicable pubkey-only; metrics are theoretical DDL model.",
    )


def backtest_ec_hnp_synthetic(n: int, k: int) -> MethodKeyResult:
    """Synthetic MSB-leak analysis on known key."""
    hnp = ec_hnp_bits_to_tractable(k, n)
    return MethodKeyResult(
        n=n,
        method="ec_hnp_synthetic",
        applicable=False,
        success=None,
        metrics=hnp,
        note=hnp["note"],
    )


def backtest_structural_negative(method_id: MethodId, n: int) -> MethodKeyResult:
    """Non-applicable JoC attacks — record explicit falsification."""
    app = applicability_secp256k1(method_id)
    return MethodKeyResult(
        n=n,
        method=method_id,
        applicable=bool(app["applicable"]),
        success=False if not app["applicable"] else None,
        metrics={"applicability": app},
        note=str(app.get("reason", "")),
    )


def backtest_method_on_key(
    method_id: MethodId,
    n: int,
    k: int,
    *,
    tier: str = "focus",
    d1_preset: D1NarrowPreset | None = None,
    r2_pct: float = 0.01,
) -> MethodKeyResult:
    """Dispatch single-method backtest for one known key."""
    if method_id == "interval_dlog":
        return backtest_interval_dlog(n, k, d1_preset=d1_preset)
    if method_id == "csp_slot":
        return backtest_csp_slot(n, k, r2_pct=r2_pct, d1_preset=d1_preset)
    if method_id == "hunt_pipeline":
        return backtest_hunt_pipeline(n, k, tier=tier)
    if method_id == "ddl_bounds":
        return backtest_ddl_bounds(n, k)
    if method_id == "ec_hnp_synthetic":
        return backtest_ec_hnp_synthetic(n, k)
    if method_id in ("cover_attack", "extension_field_ic", "genus_isogeny"):
        return backtest_structural_negative(method_id, n)
    if method_id == "reencoding_audit":
        raise ValueError("reencoding_audit is corpus-level; use run_corpus_backtest()")
    raise ValueError(f"unknown method: {method_id}")


# ---------------------------------------------------------------------------
# Pipeline integration
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HuntSlotEvaluation:
    """JoC-method evaluation for one hunt slot (pipeline hook)."""

    n: int
    r2: int
    c2: int
    delta2: int
    c1: int
    d1_lo: int
    d1_hi: int
    d1_ops_estimate: int
    full_puzzle_ops: float
    csp_reachable: bool
    methods_applicable: list[str]
    methods_inapplicable: list[str]


def evaluate_hunt_slot(
    n: int,
    *,
    r2: int,
    c2: int,
    delta2: int,
    c1: int,
    d1_lo: int,
    d1_hi: int,
    r2_pct: float = 0.01,
    d1_preset: D1NarrowPreset = "high_n_minmax",
) -> HuntSlotEvaluation:
    """
    Pipeline hook: evaluate a candidate slot with JoC method metrics.

  Use after ``wrapped_export`` / CSP search yields a leaf before GPU dispatch.
    """
    p = get_puzzle(n)
    if not p:
        raise ValueError(f"puzzle #{n} not found")
    full_ops = kangaroo_ops_estimate(math.log2(p.range_max - p.range_min + 1))
    d1_ops = d1_kangaroo_required_ops_interval(d1_lo, d1_hi)
    csp = CTheoryCSP.from_puzzle(n, r2_pct=r2_pct, d1_preset=d1_preset)
    reachable = slot_reachable(csp, r2=r2, c2=c2, delta2=delta2, c1=c1)
    applicable = [m["method"] for m in list_methods() if m["applicable"]]
    inapplicable = [m["method"] for m in list_methods() if not m["applicable"]]
    return HuntSlotEvaluation(
        n=n,
        r2=r2,
        c2=c2,
        delta2=delta2,
        c1=c1,
        d1_lo=d1_lo,
        d1_hi=d1_hi,
        d1_ops_estimate=d1_ops,
        full_puzzle_ops=full_ops,
        csp_reachable=reachable,
        methods_applicable=applicable,
        methods_inapplicable=inapplicable,
    )


def verify_known_key_roundtrip(n: int, k: int) -> bool:
    """Tier I: k == reconstruct_k(R₁, C₁, D₁) for known key."""
    r1, c1, d1 = decompose_level1(k)
    return reconstruct_k(r1, c1, d1) == k


# ---------------------------------------------------------------------------
# Corpus backtest
# ---------------------------------------------------------------------------


def _summarize_by_band(per_key: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Hit rates grouped by puzzle tier (all keys vs high-N calibration band)."""
    bands: dict[str, tuple[int, int | None]] = {
        "all": (1, None),
        "N_ge_67": (67, None),
        "N_ge_75": (75, None),
        "N_ge_105": (105, None),
        "N_105_130": (105, 130),
    }
    applicable_methods = ("interval_dlog", "csp_slot", "hunt_pipeline")
    out: dict[str, dict[str, Any]] = {}
    for label, (lo, hi) in bands.items():
        rows = [
            r for r in per_key
            if r["n"] >= lo and (hi is None or r["n"] <= hi)
        ]
        band: dict[str, Any] = {"keys": len(rows), "methods": {}}
        for mid in applicable_methods:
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
        tier_i_ok = sum(1 for r in rows if r.get("tier_i_roundtrip"))
        band["tier_i_roundtrip_pct"] = round(100 * tier_i_ok / len(rows), 1) if rows else None
        out[label] = band
    return out


def run_corpus_backtest(
    *,
    min_n: int = 1,
    tier: str = "focus",
    d1_preset: D1NarrowPreset | None = None,
    r2_pct: float = 0.01,
    methods: tuple[MethodId, ...] | None = None,
    include_reencoding_audit: bool = True,
) -> dict[str, Any]:
    """
    Run JoC method backtests on all solved pubkey puzzles with N ≥ min_n.

    Default ``min_n=1`` runs the full 83-key corpus.  D₁ preset adapts per key
    (``full`` for N<105, ``high_n_minmax`` for N≥105) unless ``d1_preset`` is set.

    Returns JSON-serialisable summary for ``output/joc_methods_backtest.json``.
    """
    method_ids = methods or tuple(
        m for m in ALL_METHOD_IDS if m != "reencoding_audit"
    )
    per_key: list[dict[str, Any]] = []
    summary: dict[str, dict[str, Any]] = {}

    for mid in method_ids:
        summary[mid] = {
            "applicable_count": 0,
            "success_count": 0,
            "tested": 0,
            "tier": METHOD_REGISTRY[mid].tier,
            "joc_ref": METHOD_REGISTRY[mid].joc_ref,
            "applicability": applicability_secp256k1(mid),
        }

    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < min_n:
            continue
        k = _puzzle_key(p)
        row: dict[str, Any] = {"n": p.number, "methods": {}}
        for mid in method_ids:
            result = backtest_method_on_key(
                mid,
                p.number,
                k,
                tier=tier,
                d1_preset=d1_preset,
                r2_pct=r2_pct,
            )
            row["methods"][mid] = asdict(result)
            s = summary[mid]
            s["tested"] += 1
            if result.applicable:
                s["applicable_count"] += 1
            if result.success:
                s["success_count"] += 1
        row["tier_i_roundtrip"] = verify_known_key_roundtrip(p.number, k)
        per_key.append(row)

    # Corpus-level re-encoding audit (optional — can be slow on full corpus)
    reenc = (
        analyze_reencoding_corpus(min_n=min_n)
        if include_reencoding_audit
        else {"skipped": True, "reason": "include_reencoding_audit=False"}
    )
    for mid in summary:
        if summary[mid]["tested"]:
            app = summary[mid]["applicable_count"]
            succ = summary[mid]["success_count"]
            summary[mid]["success_pct"] = round(100 * succ / app, 1) if app else None

    hnp_bits = [
        r["methods"]["ec_hnp_synthetic"]["metrics"].get("msb_bits_needed")
        for r in per_key
        if "ec_hnp_synthetic" in r["methods"]
    ]
    hnp_valid = [b for b in hnp_bits if b is not None]

    return {
        "min_n": min_n,
        "tier": tier,
        "d1_preset": d1_preset or "adaptive (full<N105, high_n_minmax≥105)",
        "r2_pct": r2_pct,
        "keys_tested": len(per_key),
        "by_band": _summarize_by_band(per_key),
        "methods": list(method_ids),
        "registry": [asdict(METHOD_REGISTRY[m]) for m in ALL_METHOD_IDS],
        "summary": summary,
        "reencoding_audit": reenc,
        "ec_hnp_synthetic": {
            "mean_msb_bits_needed": round(sum(hnp_valid) / len(hnp_valid), 1) if hnp_valid else None,
            "min_msb_bits": min(hnp_valid) if hnp_valid else None,
            "max_msb_bits": max(hnp_valid) if hnp_valid else None,
            "note": "Synthetic oracle on known keys; not available pubkey-only.",
        },
        "per_key": per_key,
        "pipeline_integration": {
            "evaluate_hunt_slot": "kangaroo_solver.joc_methods.evaluate_hunt_slot",
            "csp_module": "kangaroo_solver.ctheory_csp",
            "gpu_export": "kangaroo_solver.wrapped_export (unchanged)",
        },
    }
