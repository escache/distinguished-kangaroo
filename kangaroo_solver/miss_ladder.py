"""Miss ladder after a #135 GPU miss — ordered widen, never Tier-III retry.

Order:
  1. pubkey / SOLVED verify (HIT ends the ladder)
  2. D₁ complement (two_phase_high_n phase 2)
  3. full lattice / focus widen
  4. classical full-range kangaroo ~2^67.5
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from .tier_discipline import is_forbidden_method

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

STEP_COMMANDS: dict[MissStep, str] = {
    "verify_pubkey": "python3 vultr/verify_solution.py output/SOLVED.txt",
    "d1_complement": (
        "python3 export_ctheory_gpu_d1.py --tier narrow "
        "--d1-preset two_phase_high_n --d1-phase 2 -o output/ctheory_gpu_d1_p2"
    ),
    "full_lattice": (
        "python3 export_ctheory_gpu_d1.py --tier lattice --d1-preset full "
        "-o output/ctheory_gpu_d1_lattice"
    ),
    "classical_2e67": (
        "python3 solve.py export-kangaroo --puzzle 135 -o output/puzzle135_kangaroo.txt"
    ),
}


@dataclass
class LadderState:
    current: MissStep
    completed: list[str]
    next_step: MissStep | None
    next_command: str | None
    blocked: list[str]
    note: str


def next_after(completed: list[str]) -> MissStep | None:
    done = {_norm_step(s) for s in completed}
    for step in LADDER:
        if step not in done:
            return step
    return None


def _norm_step(value: str) -> str:
    return value.strip().lower().replace("-", "_")


def plan_miss_ladder(
    *,
    completed: list[str] | None = None,
    proposed_retry: str | None = None,
) -> LadderState:
    """Return the next honest widen step; block Tier-III retries."""
    completed = list(completed or [])
    blocked: list[str] = []
    if proposed_retry:
        reason = is_forbidden_method(proposed_retry)
        if reason:
            blocked.append(f"{proposed_retry}: {reason}")

    nxt = next_after(completed)
    return LadderState(
        current=completed[-1] if completed else "verify_pubkey",  # type: ignore[arg-type]
        completed=[_norm_step(s) for s in completed],
        next_step=nxt,
        next_command=STEP_COMMANDS.get(nxt) if nxt else None,
        blocked=blocked,
        note=(
            "Widen only along the miss ladder; never retry Tier III "
            "(wrapped CT, TRAILING-as-key, blind ratios, GLV-on-#135, …)."
        ),
    )


def ladder_to_dict(state: LadderState) -> dict[str, Any]:
    return asdict(state)


def write_ladder_plan(path: Path | str, state: LadderState) -> None:
    Path(path).write_text(json.dumps(ladder_to_dict(state), indent=2) + "\n")
