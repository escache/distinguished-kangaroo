"""C-Theory hunt constraint graph — variables, domains, and dependency edges."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from ..ctheory import C1_VALUES, C2_VALUES, G3_VALUES
from ..d1_narrowing import D1NarrowPreset

VariableName = Literal["gamma3", "r2", "c2", "delta2", "c1", "d1_phase"]


@dataclass
class CSPVariable:
    name: VariableName
    kind: str
    domain_size_hint: str
    depends_on: tuple[VariableName, ...]
    description: str


@dataclass
class CSPConstraint:
    id: str
    scope: tuple[VariableName, ...]
    tier: str
    description: str
    injectable: bool = True


@dataclass
class CTheoryCSPGraph:
    """Serializable CSP view of the C-Theory hunt stack."""

    puzzle: int
    variables: list[CSPVariable]
    constraints: list[CSPConstraint]
    default_order: tuple[VariableName, ...]
    architecture: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "puzzle": self.puzzle,
            "variables": [
                {
                    "name": v.name,
                    "kind": v.kind,
                    "domain_size_hint": v.domain_size_hint,
                    "depends_on": list(v.depends_on),
                    "description": v.description,
                }
                for v in self.variables
            ],
            "constraints": [
                {
                    "id": c.id,
                    "scope": list(c.scope),
                    "tier": c.tier,
                    "description": c.description,
                    "injectable": c.injectable,
                }
                for c in self.constraints
            ],
            "default_order": list(self.default_order),
            "architecture": self.architecture,
        }


def build_ctheory_csp_graph(
    puzzle: int = 135,
    *,
    d1_preset: D1NarrowPreset = "two_phase_high_n",
) -> CTheoryCSPGraph:
    """Build the hunt CSP graph for documentation and analysis exports."""
    variables = [
        CSPVariable(
            "gamma3",
            "discrete",
            f"|G3| ≤ {len(G3_VALUES)}",
            (),
            "γ₃ band index in R₂ = S₃³ + γ₃·S₃² + δ₃",
        ),
        CSPVariable(
            "r2",
            "lattice",
            "~2,429 feasible at N=135 (Tier I)",
            ("gamma3",),
            "Level-3 remainder R₂ after anchor tower collapse",
        ),
        CSPVariable(
            "c2",
            "discrete",
            f"|C2| = {len(C2_VALUES)}",
            ("r2",),
            "Carry at level 2: R₁ = R₂³ + C₂·R₂² + Δ₂",
        ),
        CSPVariable(
            "delta2",
            "interval",
            "∈ [0, R₂²); Phase-2 feasibility vs puzzle range",
            ("r2", "c2"),
            "Remainder Δ₂; full interval or strategic hint cap",
        ),
        CSPVariable(
            "c1",
            "discrete",
            f"|C1| = {len(C1_VALUES)}",
            ("r2", "c2", "delta2"),
            "Carry at level 1: k = R₁³ + C₁·R₁² + D₁",
        ),
        CSPVariable(
            "d1_phase",
            "discrete",
            "1 or 2 (two_phase_high_n)",
            ("r2", "c2", "delta2", "c1"),
            "D₁ band phase when preset uses complement intervals",
        ),
    ]
    constraints = [
        CSPConstraint(
            "anchor_tower",
            ("r2",),
            "I",
            "S₃…S₅ anchors fixed by puzzle tier N (deterministic)",
            injectable=False,
        ),
        CSPConstraint(
            "r2_feasible_lattice",
            ("r2",),
            "I",
            "R₂ ∈ feasible lattice for puzzle range",
            injectable=False,
        ),
        CSPConstraint(
            "gamma3_filter",
            ("gamma3", "r2"),
            "I",
            "γ₃ allow-list / exclude-list (SearchNarrowing)",
        ),
        CSPConstraint(
            "fused_window",
            ("r2",),
            "II",
            "R₂ within FUSED ± pct (LOO-backed heuristic)",
        ),
        CSPConstraint(
            "delta2_feasible",
            ("r2", "c2", "delta2"),
            "I",
            "Δ₂ interval non-empty for puzzle [k_lo, k_hi]",
            injectable=False,
        ),
        CSPConstraint(
            "delta2_hint_cap",
            ("delta2",),
            "II",
            "Cap Δ₂ candidates to strategic hint list (DEFAULT_DELTA2_HINTS_MAX)",
        ),
        CSPConstraint(
            "c1_order",
            ("c1",),
            "II",
            "C₁ search order from solved-neighbor statistics",
        ),
        CSPConstraint(
            "d1_band",
            ("r2", "c2", "delta2", "c1", "d1_phase"),
            "I",
            f"D₁ ∈ narrowed interval (preset={d1_preset})",
        ),
        CSPConstraint(
            "pubkey_verify",
            ("r2", "c2", "delta2", "c1"),
            "I",
            "k = R₁³ + C₁·R₁² + D₁ maps to target pubkey (Phase 3 oracle)",
            injectable=False,
        ),
    ]
    return CTheoryCSPGraph(
        puzzle=puzzle,
        variables=variables,
        constraints=constraints,
        default_order=("gamma3", "r2", "c2", "delta2", "c1", "d1_phase"),
        architecture={
            "layers": [
                "Σ (TierSurface) — anchor tower + narrowing presets",
                "CSP solver — variable assignment + prune accounting",
                "HuntSlot — (R₂,C₂,Δ₂,C₁) + D₁ band → GPU manifest",
                "BEC — bounded ECDLP certificate envelope",
            ],
            "migration_note": (
                "Inject constraints via CSPSolver.add_constraint() instead of "
                "editing phase-0/1/2/3 scripts."
            ),
            "d1_preset": d1_preset,
        },
    )
