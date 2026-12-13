"""Export configs for JeanLucPons/Kangaroo and RCKangaroo."""

from __future__ import annotations

from pathlib import Path

from .dp_parser import DistinguishedPoint, ParseResult
from .puzzle_db import PuzzleTarget


def export_kangaroo_interval(range_min: int, range_max: int, public_key: str, path: Path | str) -> Path:
    """JeanLucPons/Kangaroo input: hex min, hex max, compressed pubkey."""
    if not public_key:
        raise ValueError("public key required for kangaroo")
    if range_min > range_max:
        raise ValueError("empty kangaroo interval")
    path = Path(path)
    path.write_text(f"{range_min:x}\n{range_max:x}\n{public_key}\n")
    return path


def export_kangaroo_config(target: PuzzleTarget, path: Path | str) -> Path:
    """
    JeanLucPons/Kangaroo input file format:
      range_min (hex)
      range_max (hex)
      public_key (compressed)
    """
    if not target.public_key:
        raise ValueError(f"Puzzle #{target.number} has no public key for kangaroo")
    return export_kangaroo_interval(target.range_min, target.range_max, target.public_key, path)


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
