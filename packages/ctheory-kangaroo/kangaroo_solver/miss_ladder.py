"""Miss ladder after a hot-path miss — ordered widen, never Tier-III retry.

Order
-----
1. pubkey / SOLVED verify (HIT ends the ladder)
2. D₁ complement (``two_phase_high_n`` phase 2)
3. full lattice widen
4. classical full-range kangaroo (~2^67.5 at #135)

Widen steps prefer the modular compose path; legacy export CLIs remain as
fallbacks in the command strings.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from .tier_discipline import is_forbidden_method

__all__ = [
    "MissStep",
    "LADDER",
    "STEP_COMMANDS",
    "LadderState",
    "next_after",
    "plan_miss_ladder",
    "ladder_to_dict",
    "write_ladder_plan",
]

MissStep = Literal[
    "verify_pubkey",
    "d1_complement",
    "full_lattice",
    "classical_2e67",
]

LADDER: tuple[MissStep, ...] = (
    "verify_pubkey",
    "d1_complement",
    "full_lattice",
    "classical_2e67",
)


def _step_commands(puzzle: int = 135) -> dict[MissStep, str]:
    return {
        "verify_pubkey": "python3 vultr/verify_solution.py output/SOLVED.txt",
        "d1_complement": (
            f"python3 scripts/compose_gpu_hunt_stack.py --puzzle {puzzle} "
            f"--tier narrow --d1-preset two_phase_high_n --d1-phase 2 "
            f"-o output/ctheory_gpu_d1_p2"
        ),
        "full_lattice": (
            f"python3 scripts/compose_gpu_hunt_stack.py --puzzle {puzzle} "
            f"--tier lattice --d1-preset full -o output/ctheory_gpu_d1_lattice"
        ),
        "classical_2e67": (
            f"python3 solve.py export-kangaroo --puzzle {puzzle} "
            f"-o output/puzzle{puzzle}_kangaroo.txt"
        ),
    }


# Default #135 commands (back-compat for imports / tests).
STEP_COMMANDS: dict[MissStep, str] = _step_commands(135)


@dataclass(frozen=True)
class LadderState:
    current: MissStep
    completed: tuple[str, ...]
    next_step: MissStep | None
    next_command: str | None
    blocked: tuple[str, ...]
    note: str
    puzzle: int = 135


def _norm_step(value: str) -> str:
    return value.strip().lower().replace("-", "_")


def next_after(completed: list[str] | tuple[str, ...]) -> MissStep | None:
    done = {_norm_step(s) for s in completed}
    for step in LADDER:
        if step not in done:
            return step
    return None


def plan_miss_ladder(
    *,
    completed: list[str] | None = None,
    proposed_retry: str | None = None,
    puzzle: int = 135,
) -> LadderState:
    """Return the next honest widen step; block Tier-III retries."""
    completed_norm = tuple(_norm_step(s) for s in (completed or []))
    blocked: list[str] = []
    if proposed_retry:
        reason = is_forbidden_method(proposed_retry)
        if reason:
            blocked.append(f"{proposed_retry}: {reason}")

    nxt = next_after(completed_norm)
    cmds = _step_commands(puzzle)
    current: MissStep
    if completed_norm and completed_norm[-1] in LADDER:
        current = completed_norm[-1]  # type: ignore[assignment]
    else:
        current = "verify_pubkey"

    return LadderState(
        current=current,
        completed=completed_norm,
        next_step=nxt,
        next_command=cmds.get(nxt) if nxt else None,
        blocked=tuple(blocked),
        puzzle=puzzle,
        note=(
            "Widen only along the miss ladder; never retry Tier III "
            "(wrapped CT, TRAILING-as-key, blind ratios, GLV-on-hot-path, …)."
        ),
    )


def ladder_to_dict(state: LadderState) -> dict[str, Any]:
    return asdict(state)


def write_ladder_plan(path: Path | str, state: LadderState) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ladder_to_dict(state), indent=2) + "\n")
