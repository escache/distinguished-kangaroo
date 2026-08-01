"""Port type names for the cubic hunt stack (NSV-style compatibility)."""

from __future__ import annotations

PORTS = {
    "puzzle": "PuzzleTarget",
    "cli": "CubicLayerIndex",
    "sigma": "TierSurface",
    "slots": "list[HuntSlot]",
    "rb": "RelationBundle",
    "bec": "BoundedECDLPCert",
    "plan": "HuntPlan",
    "result": "KangarooResult",
}

# Producer → consumer edges that compose into the hot path.
HOT_PATH_EDGES: tuple[tuple[str, str], ...] = (
    ("puzzle", "sigma"),
    ("sigma", "slots"),
    ("slots", "bec"),
    ("bec", "plan"),
    ("plan", "result"),
)

# Advise-only edges (never rewrite the cubic identity).
ADVISE_EDGES: tuple[tuple[str, str], ...] = (
    ("rb", "sigma"),  # optional π weights
    ("cli", "bec"),   # audit clustering
)
