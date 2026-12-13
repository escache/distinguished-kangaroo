"""Compose typed C-Theory layers into a HuntStack (Rust base → CUDA modules)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from ..ctheory import d1_kangaroo_budget
from ..d1_narrowing import D1NarrowPreset
from ..puzzle_db import get_puzzle
from ..slot_contract import SLOT_CONTRACT_VERSION, attach_contract_metadata
from ..tier_discipline import validate_manifest
from ..wrapped_export import (
    build_anchor_slots,
    build_focus_slots,
    build_fused_ranked_slots,
    build_minimal_slots,
    build_narrow_slots,
    manifest_summary,
)
from ..executors import plan_gpu_jobs, prefer_gpu_solver, recommend_executor
from ..runtime import get_registry, rust_base_available
from .bec_cert import BoundedECDLPCert
from .hunt_slot import HuntPlan, HuntSlot
from .shortcuts import Shortcut, apply_shortcuts, stack_ops_accounting
from .tier_surface import TierSurface

ExportTier = Literal["minimal", "anchor", "narrow", "focus", "lattice", "quick", "normal", "wide"]


@dataclass
class HuntStack:
    """
    Modular product: Σ → HuntSlots → BEC, executed on Rust base (→ CUDA modules).

    External PSC/RC configs are emitted only as a bridge when needed.
    """

    puzzle: int
    sigma: TierSurface
    plan: HuntPlan
    bec: BoundedECDLPCert
    shortcuts: list[Shortcut] = field(default_factory=list)
    gpu_jobs: list[Any] = field(default_factory=list)
    pubkey: str = ""
    address: str = ""

    def as_dict(self) -> dict[str, Any]:
        runtime = get_registry().status()
        choice = (
            recommend_executor(self.plan.slots[0]).kind
            if self.plan.slots else "none"
        )
        return {
            "product": "ctheory_kangaroo",
            "architecture": runtime["architecture"],
            "slot_contract": SLOT_CONTRACT_VERSION,
            "puzzle": self.puzzle,
            "pubkey": self.pubkey,
            "address": self.address,
            "sigma": self.sigma.as_dict(),
            "plan": self.plan.as_dict(),
            "bec": self.bec.as_dict(),
            "shortcuts": [
                {"code": s.code, "message": s.message, "action": s.action}
                for s in self.shortcuts
            ],
            "stack_accounting": stack_ops_accounting(self.plan),
            "runtime": {
                "rust_base": rust_base_available(),
                "preferred_executor": choice,
                "modules": runtime["modules"],
            },
            "external_bridge": {
                "solver": prefer_gpu_solver(),
                "jobs": len(self.gpu_jobs),
                "note": "optional until CUDA d1_search ready",
            },
        }

    def write_gpu_configs(self, outdir: Path | str) -> list[GpuJob]:
        out = Path(outdir)
        self.gpu_jobs = plan_gpu_jobs(self.plan.slots, out, solver=prefer_gpu_solver())
        return self.gpu_jobs

    def seal_manifest(self, outdir: Path | str) -> dict[str, Any]:
        out = Path(outdir)
        out.mkdir(parents=True, exist_ok=True)
        configs = []
        for i, slot in enumerate(self.plan.slots):
            name = f"p{self.puzzle}_d1_{i:04d}_r{slot.r2}_c{slot.c1}.txt"
            path = out / name
            path.write_text(slot.to_kangaroo_config_text())
            configs.append({
                **{k: getattr(slot, k) for k in (
                    "id", "priority", "r2", "c2", "delta2", "r1", "c1", "r2_label",
                )},
                "d1_preset": slot.d1_preset,
                "d1_phase": slot.d1_phase,
                "d1_lo": slot.d1_lo,
                "d1_hi": slot.d1_hi,
                "q": slot.q_hex(),
                "ops_bits": slot.ops_bits,
                "width_bits": slot.width_bits,
                "algorithm": "d1_kangaroo",
                "file": str(path),
                **(
                    {"pwsk_budget": slot.pwsk_budget, "pwsk_weight": slot.pwsk_weight}
                    if slot.pwsk_budget is not None
                    else {}
                ),
            })
        manifest: dict[str, Any] = {
            **manifest_summary(self.puzzle, [
                {"r2": s.r2, "c1": s.c1, "phase3_mode": "d1"} for s in self.plan.slots
            ]),
            "tier": self.plan.tier,
            "d1_preset": self.plan.d1_preset,
            "count": len(configs),
            "configs": configs,
            "executor": {
                "kind": (
                    recommend_executor(self.plan.slots[0]).kind
                    if self.plan.slots else "none"
                ),
                "rust_base": rust_base_available(),
                "bridge_solver": prefer_gpu_solver(),
                "note": "Prefer Rust kangaroo_fast base; CUDA modules next; PSC/RC bridge only",
            },
        }
        manifest = self.bec.attach_to_manifest(manifest)
        manifest = attach_contract_metadata(manifest, puzzle=self.puzzle)
        if any(s.pwsk_budget is not None for s in self.plan.slots):
            manifest["pwsk"] = {
                "enabled": True,
                "total_budget": sum(
                    s.pwsk_budget or 0 for s in self.plan.slots
                ),
                "note": "Allocated in compose_hunt_stack (same-slot geometry)",
            }
        report = validate_manifest(manifest, puzzle=self.puzzle)
        manifest["tier_discipline"] = report.to_dict()
        if not report.ok:
            raise ValueError(
                "GPU manifest failed tier gate: "
                + "; ".join(f.message for f in report.findings if f.severity == "error")
            )
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        (out / "hunt_stack.json").write_text(json.dumps(self.as_dict(), indent=2))
        return manifest


def _raw_slots(
    n: int,
    tier: ExportTier,
    max_slots: int,
    max_delta2: int,
    *,
    r2_preset: str = "two_phase",
    use_csp: bool = False,
    csp_narrowing: str = "two_phase",
) -> list[dict[str, Any]]:
    if use_csp and tier in ("narrow", "focus", "lattice", "quick", "normal", "wide"):
        slots, _ = build_csp_slots(
            n,
            narrowing=csp_narrowing,
            max_slots=max_slots,
            max_delta2=max_delta2,
        )
        return slots
    if tier == "minimal":
        return build_minimal_slots(n, fused_first=True)
    if tier == "anchor":
        return build_anchor_slots(n, max_anchors=max_slots)
    if tier == "narrow":
        return build_narrow_slots(n, preset=r2_preset, max_slots=max_slots)
    if tier == "lattice":
        return build_fused_ranked_slots(n, max_slots=max_slots, max_delta2_per_job=max_delta2)
    if tier == "focus":
        return build_focus_slots(n, max_slots=max_slots)
    # quick/normal/wide fall through to narrow-like focus builders
    return build_focus_slots(n, max_slots=max_slots)


def compose_hunt_stack(
    puzzle: int = 140,
    *,
    tier: ExportTier = "anchor",
    r2_preset: str = "two_phase",
    d1_preset: D1NarrowPreset = "two_phase_high_n",
    d1_phase: int = 1,
    max_slots: int | None = None,
    max_delta2: int = 16,
    apply_gpu_shortcuts: bool = True,
    pwsk_total_budget: int | None = None,
    use_d1_histogram: bool = True,
    use_csp: bool = False,
    csp_narrowing: str = "two_phase",
) -> HuntStack:
    """Build Σ → slots → BEC stack; execute via Rust base / CUDA modules."""
    target = get_puzzle(puzzle)
    if target is None or not target.public_key:
        raise ValueError(f"puzzle #{puzzle} missing or has no pubkey")

    if max_slots is None:
        if tier == "minimal":
            max_slots = 1
        elif tier == "anchor":
            max_slots = 3
        else:
            max_slots = 96

    sigma = TierSurface.for_puzzle(puzzle, r2_preset=r2_preset, d1_preset=d1_preset)
    raw = _raw_slots(
        puzzle, tier, max_slots, max_delta2, r2_preset=r2_preset,
        use_csp=use_csp, csp_narrowing=csp_narrowing,
    )
    d1_raw = [s for s in raw if s.get("phase3_mode") == "d1" or s.get("algorithm") == "d1_kangaroo"]
    if not d1_raw:
        d1_raw = raw

    slots: list[HuntSlot] = []
    k_lo, k_hi = target.range_min, target.range_max
    for i, s in enumerate(d1_raw[:max_slots]):
        intervals = sigma.narrow_d1(int(s["r1"]), int(s["c1"]), k_lo, k_hi, phase=d1_phase)
        for iv in intervals:
            d1_lo, d1_hi, _steps = d1_kangaroo_budget(
                int(s["r1"]), for_gpu=True, d1_lo=iv.d1_lo, d1_hi=iv.d1_hi,
            )
            slots.append(HuntSlot(
                puzzle=puzzle,
                pubkey=target.public_key,
                r2=int(s["r2"]),
                c2=int(s.get("c2", 0)),
                delta2=int(s.get("delta2", 0)),
                r1=int(s["r1"]),
                c1=int(s["c1"]),
                d1_lo=d1_lo,
                d1_hi=d1_hi,
                d1_preset=d1_preset,
                priority=int(s.get("priority", i)),
                id=int(s.get("id", i)),
                d1_phase=iv.phase if hasattr(iv, "phase") else d1_phase,
                r2_label=str(s.get("r2_label") or ""),
                algorithm="d1_kangaroo",
            ))

    base_note = "rust_base" if rust_base_available() else "rust_base_MISSING"
    plan = HuntPlan(
        puzzle=puzzle,
        slots=slots,
        tier=tier,
        d1_preset=d1_preset,
        notes=[f"executor_pref=cuda|rust", base_note]
        + (["csp_solver=1", f"csp_narrowing={csp_narrowing}"] if use_csp else []),
    )
    shortcuts: list[Shortcut] = []
    if apply_gpu_shortcuts:
        plan, shortcuts = apply_shortcuts(
            plan,
            pwsk_total_budget=pwsk_total_budget,
            use_d1_histogram=use_d1_histogram,
        )

    bec = BoundedECDLPCert.from_plan(
        plan,
        pubkey=target.public_key,
        address=target.address or "",
        k_lo=k_lo,
        k_hi=k_hi,
    )
    return HuntStack(
        puzzle=puzzle,
        sigma=sigma,
        plan=plan,
        bec=bec,
        shortcuts=shortcuts,
        pubkey=target.public_key,
        address=target.address or "",
    )
