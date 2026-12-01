"""Live C-Theory tower numbers for the Math tab."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

try:
    from console.status import load_puzzles
except ModuleNotFoundError:
    from status import load_puzzles


def int_cbrt(n: int) -> int:
    if n <= 0:
        return 0
    x = 1 << ((n.bit_length() + 2) // 3)
    while True:
        y = (2 * x + n // (x * x)) // 3 if x else 0
        if y >= x:
            break
        x = y
    while (x + 1) ** 3 <= n:
        x += 1
    while x > 0 and x**3 > n:
        x -= 1
    return x


def split_cubic(value: int) -> tuple[int, int, int]:
    r = int_cbrt(value)
    if r <= 0:
        return 0, 0, value
    c = (value - r**3) // (r * r)
    d = value - r**3 - c * r * r
    return r, c, d


def s_anchor(n: int, level: int) -> int:
    return int(2 ** ((n - 1) / (3**level)))


def tower_for_puzzle(number: int) -> dict[str, Any]:
    puzzles = load_puzzles()
    puzzle = next((p for p in puzzles if p["number"] == number), None)
    if puzzle is None:
        raise ValueError(f"puzzle #{number} not in CSV")

    lo = int(puzzle["range_min"], 16)
    hi = int(puzzle["range_max"], 16)
    width = hi - lo + 1
    anchors = {f"S{level}": s_anchor(number, level) for level in range(3, 9)}
    payload: dict[str, Any] = {
        "number": number,
        "solved": puzzle["solved"],
        "kangaroo": puzzle["kangaroo"],
        "address": puzzle["address"],
        "public_key": puzzle["public_key"],
        "range_min": puzzle["range_min"],
        "range_max": puzzle["range_max"],
        "interval_bits": round(math.log2(width), 2) if width > 0 else 0,
        "plain_kangaroo_bits": round(math.log2(2 * math.sqrt(width)), 2) if width > 1 else 0,
        "anchors": anchors,
        "identities": {
            "k": "R₁³ + C₁·R₁² + D₁",
            "R1": "R₂³ + C₂·R₂² + Δ₂",
            "R2": "S₃³ + γ₃·S₃² + δ₃",
            "SL": "⌊2^((N−1)/3^L)⌋",
        },
    }

    fused = None
    try:
        from kangaroo_solver.ctheory import fused_r2

        fused = fused_r2(number)
        payload["fused_r2"] = round(fused, 2)
    except Exception as exc:  # noqa: BLE001
        payload["fused_error"] = str(exc)

    if puzzle["solved"]:
        row = None
        import csv
        from pathlib import Path

        csv_path = Path(__file__).resolve().parent.parent / "data" / "puzzle_targets.csv"
        with csv_path.open(newline="") as handle:
            for item in csv.DictReader(handle):
                if int(item["bits"]) == number and (item.get("private_key") or "").strip():
                    row = item
                    break
        if row:
            k = int(row["private_key"].strip(), 16)
            levels = {}
            x = k
            names = (
                ("R1", "C1", "D1"),
                ("R2", "C2", "delta2"),
                ("S3", "g3", "delta3"),
                ("S4", "g4", "delta4"),
                ("S5", "g5", "delta5"),
            )
            for r_name, c_name, d_name in names:
                r, c, d = split_cubic(x)
                levels[r_name] = r
                levels[c_name] = c
                levels[d_name] = d
                x = r
            payload["decomp"] = levels
            payload["key_prefix"] = f"{k:x}"[:16]
            if fused is not None and levels.get("R2"):
                payload["fused_error_pct"] = round(100.0 * (fused - levels["R2"]) / levels["R2"], 3)
    return payload
