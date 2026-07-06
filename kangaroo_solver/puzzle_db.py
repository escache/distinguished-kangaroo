"""Bitcoin puzzle target database."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CSV = Path(__file__).resolve().parent.parent / "solver_data" / "puzzle_targets.csv"


@dataclass(frozen=True)
class PuzzleTarget:
    number: int
    range_min: int
    range_max: int
    address: str
    hash160: str
    public_key: str
    private_key: str
    solved: bool

    @property
    def bits(self) -> int:
        return self.number

    @property
    def has_pubkey(self) -> bool:
        return bool(self.public_key)

    @property
    def kangaroo_eligible(self) -> bool:
        return self.has_pubkey and not self.solved


def load_puzzles(path: Path | str = DEFAULT_CSV) -> list[PuzzleTarget]:
    puzzles: list[PuzzleTarget] = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            puzzles.append(
                PuzzleTarget(
                    number=int(row["bits"]),
                    range_min=int(row["range_min"], 16),
                    range_max=int(row["range_max"], 16),
                    address=row["address"],
                    hash160=row["hash160_compressed"].lower(),
                    public_key=row.get("public_key", "").strip(),
                    private_key=row.get("private_key", "").strip(),
                    solved=bool(row.get("private_key", "").strip()),
                )
            )
    return puzzles


def get_puzzle(number: int, path: Path | str = DEFAULT_CSV) -> PuzzleTarget | None:
    for p in load_puzzles(path):
        if p.number == number:
            return p
    return None


def kangaroo_targets(path: Path | str = DEFAULT_CSV) -> list[PuzzleTarget]:
    return [p for p in load_puzzles(path) if p.kangaroo_eligible]
