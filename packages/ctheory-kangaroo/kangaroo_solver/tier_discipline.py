"""Tier discipline for the contract-driven #135 hunt.

C-Theory plans, kangaroo executes, agentflow enforces, everything else advises.
This module is the enforcement layer: block Tier-III retries on the hot path
without fusing falsified math (GLV, OSINT, Shor, wrapped CT, …) into the cubic
identity.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Methods that must never re-enter the #135 GPU hot path.
TIER_III_FORBIDDEN: dict[str, str] = {
    "wrapped_ct": "Wrapped CT falsified at W=7 for N≥105; use d1_kangaroo",
    "wrapped": "Alias of wrapped_ct — blocked for #135",
    "puzzle_bounded_d1": "puzzle_bounded does not narrow D1 at N≥67/#135 tier",
    "puzzle_bounded": "Alias of puzzle_bounded_d1 — blocked as D1 preset",
    "blind_ratio": "Blind universal D1/R1² heuristics (0.02–1.0) falsified",
    "trailing_as_key": "TRAILING_138 is not k135 (pubkey verify False)",
    "trailing_key": "Alias of trailing_as_key",
    "low71_as_key": "LOW71±24b scan miss (16.8M) — metadata only",
    "orbit_score": "Orbit score 9 → address falsified (0/1800)",
    "remainder_subkangaroo": "Remainder R0/ε sub-kangaroo vs full D1 falsified",
    "rest106_as_key": "REST106 / DP distances are not puzzle private keys",
    "dp_distance_as_key": "DP distances are metadata, not keys",
    "glv_d1": "GLV≠C-Theory; GLV degenerate for D1≪n at #135 — Block1/late only",
    "gcs": "GLV–Cubic composition not eligible at #135 D1 width",
    "osint_narrow": "OSINT/CLI clustering does not narrow #135 keyspace",
    "shor_hotpath": "Shor/quantum threat model is audit-only, not a hunt executor",
    "weak_entropy_hotpath": "Weak-entropy PRNG sweeps are side adapters, not #135",
    "bitcrack_135": "#135 has pubkey — use kangaroo, not HASH160/BitCrack",
}

# Allowed phase-3 algorithms on the #135 contract path.
ALLOWED_PHASE3_ALGORITHMS = frozenset({"d1_kangaroo", "pwsk"})

# Allowed D1 presets on the #135 contract path.
ALLOWED_D1_PRESETS = frozenset({"full", "high_n_minmax", "two_phase_high_n"})

# Side adapters that may run in parallel but must not rewrite the cubic plan.
SIDE_ADAPTER_TARGETS = frozenset({
    "block1_reduction",
    "block1_glv",
    "puzzle71_hash160",
    "weak_entropy",
    "shor_threat",
    "osint_prior",
    "bip32_prior",
    "literature_agent",
})


@dataclass
class GateFinding:
    code: str
    message: str
    severity: str = "error"  # error | warn | info


@dataclass
class GateReport:
    ok: bool
    findings: list[GateFinding] = field(default_factory=list)
    contract: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "findings": [
                {"code": f.code, "message": f.message, "severity": f.severity}
                for f in self.findings
            ],
            "contract": self.contract,
        }


def _norm(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def is_forbidden_method(name: str) -> str | None:
    """Return deny reason if *name* is a Tier-III / off-hot-path method."""
    key = _norm(name)
    if key in TIER_III_FORBIDDEN:
        return TIER_III_FORBIDDEN[key]
    # Fuzzy contains for composite labels like "export_wrapped_ct_slot".
    for forbidden, reason in TIER_III_FORBIDDEN.items():
        if forbidden in key:
            return reason
    return None


def validate_plan_methods(methods: list[str], *, target: str = "135") -> GateReport:
    """Gate a declared method list before any GPU spend."""
    findings: list[GateFinding] = []
    for method in methods:
        reason = is_forbidden_method(method)
        if reason:
            findings.append(GateFinding(
                code="tier_iii_blocked",
                message=f"blocked method {method!r}: {reason}",
            ))
        elif target == "135" and _norm(method) in {"glv", "glv_2d", "glv_kangaroo"}:
            findings.append(GateFinding(
                code="glv_off_hotpath",
                message="GLV kept for Block 1 / late puzzles only — not #135 hot path",
            ))
    return GateReport(ok=not any(f.severity == "error" for f in findings), findings=findings)


def validate_manifest(manifest: dict[str, Any], *, puzzle: int = 135) -> GateReport:
    """Validate an exported GPU manifest against the slot contract + Tier discipline."""
    findings: list[GateFinding] = []
    contract: dict[str, Any] = {
        "puzzle": puzzle,
        "required": ["sigma", "hunt_slot", "bec"],
        "forbidden_on_hotpath": sorted(TIER_III_FORBIDDEN),
        "allowed_algorithms": sorted(ALLOWED_PHASE3_ALGORITHMS),
        "allowed_d1_presets": sorted(ALLOWED_D1_PRESETS),
    }

    if int(manifest.get("puzzle", puzzle)) != puzzle:
        findings.append(GateFinding(
            code="wrong_puzzle",
            message=f"manifest puzzle {manifest.get('puzzle')!r} != {puzzle}",
        ))

    bec = manifest.get("bec")
    if not isinstance(bec, dict):
        findings.append(GateFinding(
            code="missing_bec",
            message="manifest missing BEC envelope (slot contract requires Σ+HS+BEC)",
        ))
    else:
        if not bec.get("schema_version"):
            findings.append(GateFinding(code="bec_schema", message="bec.schema_version missing"))
        if not bec.get("sigma"):
            findings.append(GateFinding(code="missing_sigma", message="bec.sigma (Σ(N)) missing"))
        if bec.get("manifest_sha256") in (None, ""):
            findings.append(GateFinding(
                code="missing_digest",
                message="bec.manifest_sha256 missing — finalize_manifest before GPU",
                severity="warn",
            ))
        # Ensure Tier-III calibration notes stay falsified, not promoted.
        sigma = bec.get("sigma") or {}
        for key in ("popcount_narrowing", "trailing_as_key"):
            entry = sigma.get(key) or {}
            if entry.get("status") not in (None, "falsified") and entry.get("tier") == "III":
                findings.append(GateFinding(
                    code="tier_iii_promoted",
                    message=f"sigma.{key} must remain falsified/Tier III",
                ))

    d1_preset = _norm(manifest.get("d1_preset") or (bec or {}).get("hunt", {}).get("d1_preset"))
    if d1_preset and d1_preset not in ALLOWED_D1_PRESETS:
        reason = is_forbidden_method(d1_preset) or "not on allowed #135 preset list"
        findings.append(GateFinding(
            code="bad_d1_preset",
            message=f"d1_preset {d1_preset!r} blocked: {reason}",
        ))

    configs = manifest.get("configs") or []
    if not configs:
        findings.append(GateFinding(
            code="empty_configs",
            message="manifest has no hunt slots/configs",
            severity="warn",
        ))

    for i, cfg in enumerate(configs):
        algo = _norm(cfg.get("algorithm") or cfg.get("phase3_mode") or "d1_kangaroo")
        # phase3_mode uses "d1" / "wrapped" shorthand in slot builders.
        if algo in {"d1", "d1_kangaroo"}:
            algo = "d1_kangaroo"
        elif algo in {"wrapped", "wrapped_ct"}:
            findings.append(GateFinding(
                code="wrapped_on_hotpath",
                message=f"config[{i}] uses wrapped CT — Tier III for #135",
            ))
            continue
        if algo not in ALLOWED_PHASE3_ALGORITHMS:
            reason = is_forbidden_method(algo) or f"algorithm {algo!r} not allowed"
            findings.append(GateFinding(
                code="bad_algorithm",
                message=f"config[{i}]: {reason}",
            ))

        preset = _norm(cfg.get("d1_preset") or d1_preset or "full")
        if preset and preset not in ALLOWED_D1_PRESETS:
            findings.append(GateFinding(
                code="bad_config_preset",
                message=f"config[{i}] d1_preset {preset!r} blocked",
            ))

        # Slot contract fields: Hunt Slot identity + D1 bounds.
        for req in ("r2", "r1", "c1", "d1_lo", "d1_hi"):
            if cfg.get(req) is None:
                findings.append(GateFinding(
                    code="incomplete_slot",
                    message=f"config[{i}] missing Hunt Slot field {req}",
                ))

        # Reject GLV / OSINT markers if someone stashes them on configs.
        for key, val in cfg.items():
            blob = f"{key}={val}"
            reason = is_forbidden_method(blob) if isinstance(val, str) else is_forbidden_method(str(key))
            if reason and _norm(str(key)) in TIER_III_FORBIDDEN:
                findings.append(GateFinding(
                    code="forbidden_config_key",
                    message=f"config[{i}] key {key!r}: {reason}",
                ))

    report = GateReport(
        ok=not any(f.severity == "error" for f in findings),
        findings=findings,
        contract=contract,
    )
    return report


def load_and_validate_manifest(path: Path | str, *, puzzle: int = 135) -> GateReport:
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        return GateReport(
            ok=False,
            findings=[GateFinding(code="bad_json", message="manifest must be a JSON object")],
        )
    return validate_manifest(data, puzzle=puzzle)


def deny_list_markdown() -> str:
    lines = ["# Tier III / off-hot-path deny list", ""]
    for name, reason in sorted(TIER_III_FORBIDDEN.items()):
        lines.append(f"- `{name}` — {reason}")
    lines.append("")
    lines.append("Side adapters (parallel only): " + ", ".join(sorted(SIDE_ADAPTER_TARGETS)))
    return "\n".join(lines)
