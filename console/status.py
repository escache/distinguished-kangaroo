"""Puzzle board and health snapshot for the local research console."""

from __future__ import annotations

import csv
import math
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = REPO_ROOT / "data" / "puzzle_targets.csv"
OUTPUT_ROOT = REPO_ROOT / "output"
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"

# Honest hunt board from output/PUZZLE_STATUS_NOTE.md (Aug 2026).
HUNTS = (
    {
        "id": "140",
        "label": "Puzzle #140",
        "state": "pubkey exposed — C-Theory D1 hunt",
        "missing": "GPU compute on focus-tier D1 slots. Classical full-interval kangaroo (~2^70) is not viable.",
        "status": "active",
        "btc": 14.0,
    },
    {
        "id": "135",
        "label": "Puzzle #135",
        "state": "solved (2026-07-30)",
        "missing": "Nothing — key is in data/puzzle_targets.csv and calibrates gap5/FUSED for #140.",
        "status": "solved",
        "btc": 13.5,
    },
    {
        "id": "71",
        "label": "Puzzle #71",
        "state": "address only, no pubkey",
        "missing": "The public key. Without it kangaroo/BSGS cannot run.",
        "status": "blocked",
        "btc": 7.1,
    },
    {
        "id": "block1",
        "label": "Block 1 w (Aranyn)",
        "state": "one signature",
        "missing": "A second independent equation. Recovered w ≡ A + B·d (mod n) is one equation in two unknowns.",
        "status": "blocked",
        "btc": 50.0,
    },
)


def python_executable() -> str:
    if VENV_PYTHON.is_file():
        return str(VENV_PYTHON)
    return sys.executable


def artifact_count() -> int:
    if not OUTPUT_ROOT.exists():
        return 0
    return sum(1 for path in OUTPUT_ROOT.rglob("*") if path.is_file())


def _width_bits(range_min: str, range_max: str) -> tuple[float, float]:
    try:
        lo = int(range_min, 16)
        hi = int(range_max, 16)
    except (TypeError, ValueError):
        return 0.0, 0.0
    width = hi - lo + 1
    if width <= 1:
        return 0.0, 0.0
    interval = round(math.log2(width), 2)
    kangaroo = round(math.log2(2 * math.sqrt(width)), 2)
    return interval, kangaroo


def load_puzzles() -> list[dict]:
    if not CSV_PATH.is_file():
        return []
    puzzles = []
    with CSV_PATH.open(newline="") as handle:
        for row in csv.DictReader(handle):
            pubkey = (row.get("public_key") or "").strip()
            priv = (row.get("private_key") or "").strip()
            solved = bool(priv)
            try:
                btc = float(row.get("btc_value") or 0)
            except ValueError:
                btc = 0.0
            interval_bits, kangaroo_bits = _width_bits(
                row.get("range_min", ""), row.get("range_max", "")
            )
            puzzles.append({
                "number": int(row["bits"]),
                "address": row.get("address", ""),
                "btc": btc,
                "public_key": pubkey,
                "has_pubkey": bool(pubkey),
                "solved": solved,
                "kangaroo": bool(pubkey) and not solved,
                "solve_date": (row.get("solve_date") or "").strip(),
                "range_min": row.get("range_min", ""),
                "range_max": row.get("range_max", ""),
                "hash160": (row.get("hash160_compressed") or "").strip(),
                "interval_bits": interval_bits,
                "plain_kangaroo_bits": kangaroo_bits,
            })
    return puzzles


def _timeline(puzzles: list[dict]) -> list[dict]:
    rows = [p for p in puzzles if p["solved"] and p["solve_date"]]
    rows.sort(key=lambda p: (p["solve_date"], p["number"]), reverse=True)
    return [
        {
            "number": p["number"],
            "btc": p["btc"],
            "date": p["solve_date"],
            "address": p["address"],
        }
        for p in rows[:12]
    ]


def snapshot() -> dict:
    puzzles = load_puzzles()
    solved = sum(1 for p in puzzles if p["solved"])
    kangaroo = [p for p in puzzles if p["kangaroo"]]
    unsolved = [p for p in puzzles if not p["solved"]]
    return {
        "repo": "distinguished-kangaroo",
        "focus": 140,
        "health": {
            "python": python_executable(),
            "venv": VENV_PYTHON.is_file(),
            "csv": CSV_PATH.is_file(),
            "output": OUTPUT_ROOT.is_dir(),
            "pid": os.getpid(),
        },
        "counts": {
            "puzzles": len(puzzles),
            "solved": solved,
            "unsolved": len(puzzles) - solved,
            "kangaroo_eligible": len(kangaroo),
            "artifacts": artifact_count(),
        },
        "btc": {
            "solved": round(sum(p["btc"] for p in puzzles if p["solved"]), 3),
            "unsolved": round(sum(p["btc"] for p in unsolved), 3),
            "kangaroo": round(sum(p["btc"] for p in kangaroo), 3),
        },
        "hunts": list(HUNTS),
        "kangaroo": kangaroo,
        "timeline": _timeline(puzzles),
        "puzzles": puzzles,
    }
