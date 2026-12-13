"""In-process console tools that do not spawn a research CLI."""

from __future__ import annotations

from typing import Any

try:
    from console.status import load_puzzles
except ModuleNotFoundError:
    from status import load_puzzles


def inspect_puzzle(params: dict[str, Any]) -> tuple[int, str, str]:
    puzzles = load_puzzles()
    if not puzzles:
        return 1, "", "data/puzzle_targets.csv is missing or empty\n"
    number = int(params["puzzle"]) if "puzzle" in params else 140
    if number == 0:
        eligible = [p for p in puzzles if p["kangaroo"]]
        lines = [f"{len(eligible)} kangaroo-eligible unsolved puzzles (pubkey known, no key):\n"]
        for puzzle in eligible:
            lines.append(
                f"  #{puzzle['number']:<3} {puzzle['btc']:>6} BTC  {puzzle['address']}"
            )
        return 0, "\n".join(lines) + "\n", ""
    puzzle = next((p for p in puzzles if p["number"] == number), None)
    if puzzle is None:
        return 1, "", f"puzzle #{number} is not in the CSV\n"
    state = (
        "solved" if puzzle["solved"]
        else "kangaroo-eligible" if puzzle["kangaroo"]
        else "address-only (no pubkey)"
    )
    lines = [
        f"Puzzle #{puzzle['number']}",
        f"  state     {state}",
        f"  btc       {puzzle['btc']}",
        f"  address   {puzzle['address']}",
        f"  range     0x{puzzle['range_min']} .. 0x{puzzle['range_max']}",
        f"  pubkey    {puzzle['public_key'] or '(none)'}",
        f"  solved    {puzzle['solve_date'] or 'no'}",
    ]
    if puzzle["kangaroo"]:
        lines.append("  next      decompose-tier / export-kangaroo for this number")
    elif not puzzle["solved"]:
        lines.append("  next      kangaroo cannot run until a pubkey is revealed")
    return 0, "\n".join(lines) + "\n", ""


REGISTRY = {
    "inspect_puzzle": inspect_puzzle,
}
