"""Shortcuts — prefer Rust base; block Tier-III; skip if already solved."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..executors import ExecutorChoice, recommend_executor
from ..tier_discipline import is_forbidden_method
from .hunt_slot import HuntPlan, HuntSlot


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
    notes: list[Shortcut] = []
    slots = list(plan.slots)

    sp = Path(solved_path) if solved_path else None
    if sp and sp.is_file() and "private_key" in sp.read_text():
        notes.append(Shortcut(
            "solved_exists",
            f"{sp} already has private_key — skip search",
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

    reordered = sorted(slots, key=lambda s: (s.priority, s.r2, s.c1))
    if reordered and slots and reordered[0].id != slots[0].id:
        notes.append(Shortcut(
            "minimal_first",
            f"order starts at r2={reordered[0].r2}",
            "reorder",
        ))
    slots = reordered

    if slots:
        choice: ExecutorChoice = recommend_executor(slots[0])
        notes.append(Shortcut(
            "executor",
            f"{choice.kind}/{choice.detail}: {choice.reason}",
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
