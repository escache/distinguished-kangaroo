"""Range reduction analysis and search-window planning for bounded ECDLP."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .block1 import A, B, TRAILING_138, trailing_bit_range
from .glv import glv_decompose, glv_half_bits
from .puzzle_db import get_puzzle, load_puzzles
from .secp256k1 import N

DIST32 = TRAILING_138 >> 106
REST106 = TRAILING_138 & ((1 << 106) - 1)
LOW71 = TRAILING_138 & ((1 << 71) - 1)
XOR_DISTANCES = 0x55536FB  # XOR of DP06/08/10/11 walk distances


@dataclass(frozen=True)
class SearchWindow:
    label: str
    range_min: int
    range_max: int
    center: int
    source: str

    @property
    def width(self) -> int:
        return self.range_max - self.range_min + 1

    @property
    def bits(self) -> float:
        return math.log2(self.width) if self.width > 0 else 0.0


def centered_window(center: int, bits: int, label: str, source: str) -> SearchWindow:
    half = 1 << (bits - 1)
    lo = max(1, center - half)
    hi = min(N - 1, center + half - 1)
    return SearchWindow(label=label, range_min=lo, range_max=hi, center=center, source=source)


def kangaroo_ops_estimate(bits: float) -> float:
    """Expected group ops ≈ 2.08·√W for Pollard kangaroo (width 2^bits)."""
    return 2.08 * (2 ** (bits / 2))


def optimal_dp_bits(width: int) -> int:
    """Heuristic DP mask bits: ~½·log₂(width), clamped for table size."""
    w = max(width, 1)
    target = max(8, int(math.log2(w) // 2) - 3)
    return min(22, max(10, target))


def dp_storage_key(x: int) -> int:
    """Distinguished points are keyed by x (negation (x,y)→(x,−y) preserves x)."""
    return x


def linear_image(lo: int, hi: int, coeff: int, offset: int) -> tuple[int, int]:
    """Image of [lo, hi] under k ↦ (coeff·k + offset) mod n (conservative bounds)."""
    vals = [(coeff * k + offset) % N for k in (lo, hi)]
    return min(vals), max(vals)


def puzzle_overlap(lo: int, hi: int, puzzle_num: int) -> dict:
    p = get_puzzle(puzzle_num)
    if not p:
        return {"error": f"no puzzle #{puzzle_num}"}
    overlap_lo = max(lo, p.range_min)
    overlap_hi = min(hi, p.range_max)
    if overlap_lo > overlap_hi:
        return {"puzzle": puzzle_num, "overlaps": False}
    w = overlap_hi - overlap_lo + 1
    return {
        "puzzle": puzzle_num,
        "overlaps": True,
        "overlap_lo": hex(overlap_lo),
        "overlap_hi": hex(overlap_hi),
        "overlap_bits": round(math.log2(w), 2),
        "solved": p.solved,
    }


def metadata_centers() -> list[tuple[str, int]]:
    """Known metadata-derived scalar centers (TRAILING, Aranyn coeffs, etc.)."""
    return [
        ("TRAILING_138", TRAILING_138),
        ("rest106", REST106),
        ("dist32<<106", DIST32 << 106),
        ("LOW71", LOW71),
        ("XOR_distances", XOR_DISTANCES),
        ("A_z/s", A),
        ("B_r/s", B),
    ]


def gap_metadata_centers(gap_file: str | None = None) -> list[tuple[str, int]]:
    """Centers decoded from DP metadata gaps (512/1024/256/138 bits)."""
    if gap_file is None:
        return []
    from .dp_gap_decoder import decode_gap_file

    return decode_gap_file(gap_file).centers


def candidate_windows(
    max_center_bits: int = 80,
    *,
    gap_file: str | None = None,
    gap_bit_widths: tuple[int, ...] = (40, 48, 52, 58, 62, 64, 66, 70, 72, 74),
) -> list[SearchWindow]:
    """Generate reduction windows from metadata-derived and gap-decoded centers."""
    centers = list(metadata_centers())
    centers.extend(gap_metadata_centers(gap_file))

    windows: list[SearchWindow] = []
    seen_labels: set[str] = set()
    for cname, center in centers:
        c = center % N
        for bits in gap_bit_widths:
            if bits > max_center_bits:
                continue
            label = f"{cname}±{bits}b"
            if label in seen_labels:
                continue
            seen_labels.add(label)
            windows.append(centered_window(c, bits, label, cname))

    # Puzzle-native full ranges (structural reduction, not trailing-centered).
    for num in (71, 105, 135):
        p = get_puzzle(num)
        if p and p.public_key and not p.solved:
            windows.append(
                SearchWindow(
                    label=f"puzzle#{num}-full",
                    range_min=p.range_min,
                    range_max=p.range_max,
                    center=(p.range_min + p.range_max) // 2,
                    source=f"puzzle_{num}_range",
                )
            )

    # Trailing standard export window.
    lo, hi = trailing_bit_range(66)
    windows.append(
        SearchWindow(
            label="trailing-66-standard",
            range_min=lo,
            range_max=hi,
            center=TRAILING_138,
            source="trailing_bit_range(66)",
        )
    )
    return windows


def rank_windows(windows: list[SearchWindow]) -> list[dict]:
    """Rank by estimated kangaroo cost (lower ops = better)."""
    rows = []
    for w in windows:
        rows.append(
            {
                "label": w.label,
                "bits": round(w.bits, 2),
                "ops_2sqrt": f"{kangaroo_ops_estimate(w.bits):.2e}",
                "dp_bits": optimal_dp_bits(w.width),
                "center": hex(w.center),
                "lo": hex(w.range_min),
                "hi": hex(w.range_max),
                "source": w.source,
                "puzzle135": puzzle_overlap(w.range_min, w.range_max, 135),
                "puzzle71": puzzle_overlap(w.range_min, w.range_max, 71),
            }
        )
    return sorted(rows, key=lambda r: r["bits"])


def reduction_techniques() -> list[dict]:
    """Catalog of speed / space reduction methods and repo status."""
    return [
        {
            "technique": "Linear w↔d binding (Aranyn)",
            "space_factor": "2 unknowns → 1 ECDLP",
            "speed_factor": "1×",
            "status": "implemented",
            "module": "kangaroo_solver/block1.py",
        },
        {
            "technique": "Trailing metadata window",
            "space_factor": "2^256 → 2^66 (heuristic)",
            "speed_factor": "2^95 fewer ops vs full",
            "status": "implemented; CPU miss",
            "module": "trailing_bit_range()",
        },
        {
            "technique": "Cached jump table (precomputed j·G)",
            "space_factor": "1×",
            "speed_factor": "~2–4× CPU",
            "status": "implemented",
            "module": "kangaroo_solver/kangaroo.py pollard_kangaroo_fast",
        },
        {
            "technique": "Scaled tame herd (∝ W^¼)",
            "space_factor": "more memory",
            "speed_factor": "~1.5–2× collision rate",
            "status": "implemented",
            "module": "pollard_kangaroo_fast",
        },
        {
            "technique": "Adaptive DP bit mask",
            "space_factor": "tunable memory",
            "speed_factor": "optimal √W collision",
            "status": "implemented",
            "module": "optimal_dp_bits()",
        },
        {
            "technique": "BSGS for ≤40-bit sub-windows",
            "space_factor": "√W memory",
            "speed_factor": "O(√W) deterministic",
            "status": "implemented",
            "module": "hunt_block1.py bsgs()",
        },
        {
            "technique": "GLV endomorphism (half-scalar mul)",
            "space_factor": "128+128 bit decomposition",
            "speed_factor": "~2× scalar mul",
            "status": "implemented (analysis)",
            "module": "kangaroo_solver/glv.py",
        },
        {
            "technique": "GLV 2D kangaroo (full 256-bit)",
            "space_factor": "2^128 → 2^64 per dim",
            "speed_factor": "~2^32 vs naive",
            "status": "not_implemented",
            "module": "—",
        },
        {
            "technique": "4-kangaroo / Gaudry-Schost (~1.71√W)",
            "space_factor": "1×",
            "speed_factor": "~1.21× fewer group ops vs 2.08√W",
            "status": "not_implemented",
            "module": "— (see ePrint 2010/617)",
        },
        {
            "technique": "High-variance step sets (Lethargic Kangaroo)",
            "space_factor": "1×",
            "speed_factor": "avoid 12–15% wall-time penalty",
            "status": "partial (Python power-of-two jumps; GPU bridges unaudited)",
            "module": "kangaroo_solver/kangaroo.py _precompute_jumps",
        },
        {
            "technique": "Tag-tracing multi-dim Gaudry-Schost",
            "space_factor": "2D walk geometry",
            "speed_factor": "~12× per-iteration (2076-bit expts)",
            "status": "not_implemented",
            "module": "— (see ePrint 2023/160; GLV path)",
        },
        {
            "technique": "GPU RCKangaroo / JeanLucPons",
            "space_factor": "1×",
            "speed_factor": "100–1000× vs CPU",
            "status": "export only",
            "module": "export.py, run_forward.py",
        },
        {
            "technique": "DP workfile merge (11 binary DPs)",
            "space_factor": "instant if collision exists",
            "speed_factor": "skip search",
            "status": "partial (no GPU merge)",
            "module": "collision.py",
        },
        {
            "technique": "Puzzle-tier range overlap (#135)",
            "space_factor": "2^256 → 2^134",
            "speed_factor": "2^61 vs full",
            "status": "documented",
            "module": "puzzle_unlock_relationships",
        },
        {
            "technique": "DP metadata gap decode (512/1024/256b)",
            "space_factor": "new centers from binary gaps",
            "speed_factor": "enables ±40–58b gap windows",
            "status": "implemented",
            "module": "kangaroo_solver/dp_gap_decoder.py",
        },
        {
            "technique": "Multi-target 58–74b window export",
            "space_factor": "Block1 + signer + #135",
            "speed_factor": "GPU-ready configs",
            "status": "implemented",
            "module": "kangaroo_solver/reduction_export.py",
        },
    ]

