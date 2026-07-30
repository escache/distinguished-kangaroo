"""GPU-path shortcuts — cut wasted work without changing cubic math."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..tier_discipline import is_forbidden_method
from .hunt_slot import HuntPlan, HuntSlot
from ..executors import ExecutorChoice, recommend_executor


@dataclass(frozen=True)
class Shortcut:
    code: str
    message: str
    action: str  # skip | reorder | block | prefer


def apply_shortcuts(
    plan: HuntPlan,
    *,
    solved_path: Path | str | None = Path("output/SOLVED.txt"),
    proposed_methods: list[str] | None = None,
) -> tuple[HuntPlan, list[Shortcut]]:
    """
    GPU-oriented shortcuts:

    1. HIT already on disk → empty plan (skip GPU)
    2. Block Tier-III method proposals
    3. Prefer FUSED-nearest / priority-0 slots first (minimal-first reorder)
    4. Drop zero-width slots
    """
    notes: list[Shortcut] = []
    slots = list(plan.slots)

    sp = Path(solved_path) if solved_path else None
    if sp and sp.is_file() and "private_key" in sp.read_text():
        notes.append(Shortcut(
            "solved_exists",
            f"{sp} already has private_key — skip GPU batch",
            "skip",
        ))
        return HuntPlan(
            puzzle=plan.puzzle,
            slots=[],
            tier=plan.tier,
            d1_preset=plan.d1_preset,
            notes=plan.notes + ["shortcut:solved_exists"],
        ), notes

    for method in proposed_methods or []:
        reason = is_forbidden_method(method)
        if reason:
            notes.append(Shortcut("tier_iii_block", f"{method}: {reason}", "block"))

    before = len(slots)
    slots = [s for s in slots if s.width > 0]
    if len(slots) < before:
        notes.append(Shortcut(
            "drop_empty",
            f"dropped {before - len(slots)} zero-width slots",
            "skip",
        ))

    # Minimal-first: lowest priority, then nearest fused (already encoded in priority).
    reordered = sorted(slots, key=lambda s: (s.priority, s.r2, s.c1))
    if reordered and slots and reordered[0].id != slots[0].id:
        notes.append(Shortcut(
            "minimal_first",
            f"GPU order starts at r2={reordered[0].r2} (FUSED-nearest / priority)",
            "reorder",
        ))
    slots = reordered

    # Annotate preferred executor per leading slot (GPU).
    if slots:
        choice: ExecutorChoice = recommend_executor(slots[0], force_gpu=True)
        notes.append(Shortcut(
            "executor",
            f"{choice.kind}/{choice.solver}: {choice.reason}",
            "prefer",
        ))

    return HuntPlan(
        puzzle=plan.puzzle,
        slots=slots,
        tier=plan.tier,
        d1_preset=plan.d1_preset,
        notes=plan.notes + [f"shortcut:{s.code}" for s in notes],
    ), notes


def recommend_executor_for_slot(slot: HuntSlot, **kwargs: Any) -> ExecutorChoice:
    return recommend_executor(slot, **kwargs)
