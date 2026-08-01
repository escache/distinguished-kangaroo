"""Decode inter-DP metadata gaps (512 / 1024 / 256 / 138 bits) into search centers."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import reduce
from operator import xor
from pathlib import Path
from typing import Iterator

from .block1 import TRAILING_138
from .dp_parser import DistinguishedPoint, ParseResult, parse_file
from .puzzle_db import get_puzzle, load_puzzles
from .secp256k1 import N, is_valid_x

# Standard field widths to scan inside each metadata gap (MSB-first).
_FIELD_WIDTHS = (32, 64, 128, 256)
# Puzzle tiers referenced by the binary distance ladder.
_LADDER_PUZZLES = (29, 30, 31, 66, 71, 105, 135)


@dataclass(frozen=True)
class GapField:
    """One integer extracted from a DP metadata gap."""

    dp_index: int
    offset_bits: int
    width_bits: int
    value: int
    kind: str  # head | tail | slice | half | full
    puzzle_hits: tuple[int, ...] = ()
    is_curve_x: bool = False

    @property
    def label(self) -> str:
        return f"DP{self.dp_index:02d}_gap_{self.kind}_{self.width_bits}b@{self.offset_bits}"


@dataclass
class GapDecodeResult:
    bit_string: str
    fields: list[GapField]
    centers: list[tuple[str, int]]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "notes": self.notes,
            "field_count": len(self.fields),
            "center_count": len(self.centers),
            "fields": [
                {
                    "label": f.label,
                    "dp": f.dp_index,
                    "offset_bits": f.offset_bits,
                    "width_bits": f.width_bits,
                    "value_hex": hex(f.value),
                    "kind": f.kind,
                    "puzzle_hits": list(f.puzzle_hits),
                    "is_curve_x": f.is_curve_x,
                }
                for f in self.fields
            ],
            "centers": [{"label": label, "value_hex": hex(value)} for label, value in self.centers],
        }


def _puzzle_hits(value: int) -> tuple[int, ...]:
    if value <= 0 or value >= N:
        return ()
    hits: list[int] = []
    for p in load_puzzles():
        if p.range_min <= value <= p.range_max:
            hits.append(p.number)
    return tuple(sorted(set(hits)))


def _interesting_ladder_hits(value: int) -> tuple[int, ...]:
    hits = [n for n in _LADDER_PUZZLES if (t := get_puzzle(n)) and t.range_min <= value <= t.range_max]
    return tuple(hits)


def _iter_gap_slices(meta: str) -> Iterator[tuple[str, int, int]]:
    """Yield (kind, offset_bits, width_bits) slices to decode."""
    n = len(meta)
    if n == 0:
        return
    yield "full", 0, n
    for w in _FIELD_WIDTHS:
        if n >= w:
            yield "head", 0, w
            yield "tail", n - w, w
    for off in range(0, max(0, n - 255), 256):
        yield "slice", off, 256
    if n >= 512:
        for half in (0, 256):
            yield "half", half, 256


def _decode_point_gap(point: DistinguishedPoint) -> list[GapField]:
    if not point.metadata_bits:
        return []
    meta = point.metadata_bits
    fields: list[GapField] = []
    seen: set[tuple[int, int, int]] = set()
    for kind, off, width in _iter_gap_slices(meta):
        if width <= 0 or off + width > len(meta):
            continue
        key = (off, width, kind == "full")
        if key in seen:
            continue
        seen.add(key)
        value = int(meta[off : off + width], 2)
        if value <= 0:
            continue
        fields.append(
            GapField(
                dp_index=point.index,
                offset_bits=off,
                width_bits=width,
                value=value % N,
                kind=kind,
                puzzle_hits=_puzzle_hits(value),
                is_curve_x=width == 256 and is_valid_x(value),
            )
        )
    return fields


def _ladder_xor_centers(fields: list[GapField]) -> list[tuple[str, int]]:
    """XOR of 32-bit head fields from DP06/08/10/11 (matches XOR_DISTANCES pattern)."""
    heads = [f for f in fields if f.kind == "head" and f.width_bits == 32 and f.dp_index in (6, 8, 10, 11)]
    if len(heads) < 2:
        return []
    val = reduce(xor, (f.value for f in heads))
    if val <= 0:
        return []
    return [("gap_XOR_head32_DP06_08_10_11", val)]


def _trailing_subcenters(result: ParseResult) -> list[tuple[str, int]]:
    """DP11 trailing decomposition (32b distance + 106b suffix)."""
    if not result.trailing_bits:
        return []
    meta = result.trailing_bits
    out: list[tuple[str, int]] = []
    if len(meta) >= 32:
        dist32 = int(meta[:32], 2)
        out.append(("gap_DP11_dist32", dist32))
    if len(meta) > 32:
        rest = int(meta[32:], 2)
        out.append(("gap_DP11_rest106", rest))
    if len(meta) >= 32:
        out.append(("gap_TRAILING_138", TRAILING_138))
    return out


def decode_dp_gaps(bits_or_result: str | ParseResult) -> GapDecodeResult:
    """
    Decode metadata gaps after DP06, DP08, DP10, DP11 (and any other non-zero gaps).

    Returns integer fields plus deduplicated search centers for reduction windows.
    """
    if isinstance(bits_or_result, ParseResult):
        result = bits_or_result
    elif Path(bits_or_result).is_file():
        result = parse_file(bits_or_result)
    else:
        from .dp_parser import parse_binary_layout

        result = parse_binary_layout(bits_or_result)

    fields: list[GapField] = []
    for point in result.points:
        fields.extend(_decode_point_gap(point))

    centers: dict[str, int] = {}
    for f in fields:
        if f.puzzle_hits or _interesting_ladder_hits(f.value):
            centers[f.label] = f.value
        if f.is_curve_x:
            centers[f"{f.label}_xcoord"] = f.value

    for label, value in _ladder_xor_centers(fields):
        centers[label] = value
    for label, value in _trailing_subcenters(result):
        if value > 0:
            centers[label] = value % N

    # Promote ladder head-32b fields (puzzle #29–#31 tier hints).
    for f in fields:
        if f.kind == "head" and f.width_bits == 32 and f.dp_index in (6, 8, 10, 11):
            centers.setdefault(f"gap_ladder_{f.label}", f.value)

    notes = [
        f"Decoded {len(fields)} fields from {sum(1 for p in result.points if p.metadata_len)} metadata gaps",
        f"Derived {len(centers)} search centers",
    ]
    gap_sizes = sorted({p.metadata_len for p in result.points if p.metadata_len})
    if gap_sizes:
        notes.append(f"Gap sizes (bits): {gap_sizes}")

    return GapDecodeResult(
        bit_string=result.bit_string,
        fields=fields,
        centers=sorted(centers.items()),
        notes=notes,
    )


def decode_gap_file(path: str) -> GapDecodeResult:
    return decode_dp_gaps(parse_file(path))
