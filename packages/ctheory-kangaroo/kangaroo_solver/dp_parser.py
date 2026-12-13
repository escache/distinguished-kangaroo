"""Parse distinguished point binary dumps into structured records."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .secp256k1 import is_valid_x

# Bit positions discovered by sliding-window search on the user binary.
KNOWN_X_BIT_POSITIONS = [0, 256, 512, 768, 1024, 1280, 2048, 2304, 3584, 3840, 4352]


@dataclass
class DistinguishedPoint:
    index: int
    x: int
    bit_offset: int
    distance: int | None = None
    herd: str | None = None  # "tame" | "wild" | None
    metadata_bits: str = ""
    metadata_len: int = 0

    @property
    def x_hex(self) -> str:
        return format(self.x, "064x")


@dataclass
class ParseResult:
    bit_string: str
    points: list[DistinguishedPoint]
    trailing_bits: str = ""
    notes: list[str] = field(default_factory=list)


def load_bit_string(path: Path | str) -> str:
    text = Path(path).read_text()
    text = text.replace("8", "0")  # transcription fix
    match = re.search(r"([01]+)", text)
    if not match:
        raise ValueError(f"No binary data found in {path}")
    return match.group(1)


def _parse_distance_from_metadata(meta: str) -> int | None:
    if not meta:
        return None
    candidates = []
    if len(meta) >= 32:
        candidates.append(int(meta[:32], 2))
    if len(meta) >= 64:
        candidates.append(int(meta[:64], 2))
    if len(meta) >= 128:
        candidates.append(int(meta[:128], 2))
    # Prefer shortest plausible walk distance (32-bit) when available.
    return candidates[0] if candidates else None


def parse_binary_layout(bits: str) -> ParseResult:
    """Parse using discovered x positions and inter-gap metadata."""
    notes: list[str] = []
    points: list[DistinguishedPoint] = []

    for i, pos in enumerate(KNOWN_X_BIT_POSITIONS):
        x = int(bits[pos : pos + 256], 2)
        if not is_valid_x(x):
            notes.append(f"Point {i + 1} at bit {pos} failed curve validation")
            continue

        meta_start = pos + 256
        meta_end = KNOWN_X_BIT_POSITIONS[i + 1] if i + 1 < len(KNOWN_X_BIT_POSITIONS) else len(bits)
        meta = bits[meta_start:meta_end]
        distance = _parse_distance_from_metadata(meta)

        points.append(
            DistinguishedPoint(
                index=i + 1,
                x=x,
                bit_offset=pos,
                distance=distance,
                metadata_bits=meta,
                metadata_len=len(meta),
            )
        )

    last_end = KNOWN_X_BIT_POSITIONS[-1] + 256
    trailing = bits[last_end:]
    if trailing:
        notes.append(f"{len(trailing)} trailing bits after final x-coordinate")

    notes.append(
        f"Extracted {len(points)} valid x-coordinates; "
        f"{sum(1 for p in points if p.distance is not None)} include distance metadata"
    )
    return ParseResult(bit_string=bits, points=points, trailing_bits=trailing, notes=notes)


def parse_non_overlapping_chunks(bits: str) -> list[int]:
    """Fallback: non-overlapping 256-bit chunks."""
    xs: list[int] = []
    for i in range(0, len(bits), 256):
        chunk = bits[i : i + 256]
        if len(chunk) < 256:
            break
        x = int(chunk, 2)
        if is_valid_x(x):
            xs.append(x)
    return xs


def parse_file(path: Path | str) -> ParseResult:
    bits = load_bit_string(path)
    return parse_binary_layout(bits)
