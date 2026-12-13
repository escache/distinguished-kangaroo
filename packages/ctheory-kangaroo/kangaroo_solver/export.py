"""Export configs for JeanLucPons/Kangaroo and RCKangaroo."""

from __future__ import annotations

from pathlib import Path

from .dp_parser import DistinguishedPoint, ParseResult
from .puzzle_db import PuzzleTarget


def export_kangaroo_config(target: PuzzleTarget, path: Path | str) -> Path:
    """
    JeanLucPons/Kangaroo input file format:
      range_min (hex)
      range_max (hex)
      public_key (compressed)
    """
    if not target.public_key:
        raise ValueError(f"Puzzle #{target.number} has no public key for kangaroo")

    path = Path(path)
    content = (
        f"{target.range_min:x}\n"
        f"{target.range_max:x}\n"
        f"{target.public_key}\n"
    )
    path.write_text(content)
    return path


def export_dp_set(points: list[DistinguishedPoint], path: Path | str) -> Path:
    """Export parsed DPs as JSON-friendly text for collision services."""
    path = Path(path)
    lines = ["# x_hex distance herd bit_offset metadata_len"]
    for p in points:
        dist = "" if p.distance is None else str(p.distance)
        herd = p.herd or "?"
        lines.append(f"{p.x_hex} {dist} {herd} {p.bit_offset} {p.metadata_len}")
    path.write_text("\n".join(lines) + "\n")
    return path


def export_work_report(result: ParseResult, path: Path | str) -> Path:
    path = Path(path)
    lines = ["# Kangaroo distinguished point parse report", ""]
    for note in result.notes:
        lines.append(f"# {note}")
    lines.append("")
    for p in result.points:
        lines.append(
            f"DP{p.index:02d} x={p.x_hex} dist={p.distance} meta={p.metadata_len}b @{p.bit_offset}"
        )
    path.write_text("\n".join(lines) + "\n")
    return path
