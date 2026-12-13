"""Shortcuts — prefer Rust base; block Tier-III; skip if already solved."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ..executors import ExecutorChoice, recommend_executor
from ..pwsk_budget import allocate_slot_budgets
from ..tier_discipline import is_forbidden_method
from .hunt_slot import HuntPlan, HuntSlot


@dataclass(frozen=True)
class Shortcut:
    code: str
    message: str
    action: str  # skip | reorder | block | prefer | allocate | account


def _slot_key(slot: HuntSlot) -> tuple[int, int, int, int, int]:
    return (slot.r2, slot.c1, slot.d1_lo, slot.d1_hi, slot.d1_phase)


def _sort_slots(slots: list[HuntSlot]) -> list[HuntSlot]:
    """Priority first, then PWSK weight (high → low), then cheaper slots."""
    return sorted(
        slots,
        key=lambda s: (
            s.priority,
            -(s.pwsk_weight or 0.0),
            s.ops_bits,
            s.r2,
            s.c1,
        ),
    )


def stack_ops_accounting(plan: HuntPlan) -> dict[str, Any]:
    """Honest combined ops estimate for a multi-slot plan."""
    if not plan.slots:
        return {
            "slots": 0,
            "ops_bits_mean": 0.0,
            "ops_bits_sum_est": 0.0,
            "width_bits_mean": 0.0,
        }
    ops_bits = [s.ops_bits for s in plan.slots]
    width_bits = [s.width_bits for s in plan.slots]
    total_ops = sum(2.0 ** b for b in ops_bits)
    return {
        "slots": len(plan.slots),
        "ops_bits_mean": round(sum(ops_bits) / len(ops_bits), 2),
        "ops_bits_sum_est": round(math.log2(total_ops), 2) if total_ops > 0 else 0.0,
        "width_bits_mean": round(sum(width_bits) / len(width_bits), 2),
    }


def apply_pwsk_to_plan(
    plan: HuntPlan,
    *,
    total_budget: int,
    use_d1_histogram: bool = True,
) -> tuple[HuntPlan, Shortcut | None]:
    """Attach PWSK hop budgets; geometry unchanged."""
    if not plan.slots:
        return plan, None
    if total_budget < len(plan.slots):
        raise ValueError("total_budget must be ≥ number of slots")

    configs = [
        {
            "r2": s.r2,
            "r1": s.r1,
            "d1_lo": s.d1_lo,
            "d1_hi": s.d1_hi,
            "algorithm": s.algorithm,
        }
        for s in plan.slots
    ]
    allocated = allocate_slot_budgets(
        configs,
        total_budget=total_budget,
        n=plan.puzzle,
        use_d1_histogram=use_d1_histogram,
    )
    slots = [
        replace(
            slot,
            pwsk_budget=cfg["pwsk_budget"],
            pwsk_weight=cfg["pwsk_weight"],
        )
        for slot, cfg in zip(plan.slots, allocated)
    ]
    note = Shortcut(
        "pwsk_allocate",
        f"allocated {total_budget} hops across {len(slots)} slots",
        "allocate",
    )
    return HuntPlan(
        puzzle=plan.puzzle,
        slots=slots,
        tier=plan.tier,
        d1_preset=plan.d1_preset,
        notes=plan.notes + ["shortcut:pwsk_allocate"],
    ), note


def apply_shortcuts(
    plan: HuntPlan,
    *,
    solved_path: Path | str | None = Path("output/SOLVED.txt"),
    proposed_methods: list[str] | None = None,
    pwsk_total_budget: int | None = None,
    use_d1_histogram: bool = True,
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

    seen: set[tuple[int, int, int, int, int]] = set()
    deduped: list[HuntSlot] = []
    for slot in slots:
        key = _slot_key(slot)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(slot)
    if len(deduped) < len(slots):
        notes.append(Shortcut(
            "dedupe",
            f"dropped {len(slots) - len(deduped)} duplicate slots",
            "skip",
        ))
    slots = deduped

    if pwsk_total_budget is not None:
        interim = HuntPlan(
            puzzle=plan.puzzle,
            slots=slots,
            tier=plan.tier,
            d1_preset=plan.d1_preset,
            notes=plan.notes,
        )
        interim, pwsk_note = apply_pwsk_to_plan(
            interim,
            total_budget=pwsk_total_budget,
            use_d1_histogram=use_d1_histogram,
        )
        slots = interim.slots
        if pwsk_note:
            notes.append(pwsk_note)

    reordered = _sort_slots(slots)
    if reordered and slots and (
        reordered[0].id != slots[0].id
        or reordered[0].pwsk_weight != slots[0].pwsk_weight
    ):
        lead = reordered[0]
        weight = f" pwsk={lead.pwsk_weight:.4f}" if lead.pwsk_weight else ""
        notes.append(Shortcut(
            "minimal_first",
            f"order starts at r2={lead.r2}{weight}",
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

    accounting = stack_ops_accounting(
        HuntPlan(plan.puzzle, slots, plan.tier, plan.d1_preset),
    )
    notes.append(Shortcut(
        "stack_accounting",
        (
            f"{accounting['slots']} slots; "
            f"ops≈2^{accounting['ops_bits_sum_est']} total "
            f"(mean 2^{accounting['ops_bits_mean']}/slot)"
        ),
        "account",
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
