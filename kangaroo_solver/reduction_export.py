"""Export kangaroo configs for Block1, signer, and puzzle #135 across bit-width windows."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .block1 import PUBLIC_KEY_COMPRESSED, SIGNER_PUBLIC_KEY, get_block1_target
from .dp_gap_decoder import GapDecodeResult, decode_dp_gaps
from .export import export_kangaroo_config
from .puzzle_db import PuzzleTarget, get_puzzle
from .reduction import (
    SearchWindow,
    candidate_windows,
    centered_window,
    kangaroo_ops_estimate,
    optimal_dp_bits,
    rank_windows,
)

DEFAULT_GAP_FILE = Path("solver_data/original_binary_input.txt")
EXPORT_ROOT = Path("output/forward/reduction_windows")

# Widths requested for the 58–74b sweep (includes 52/62 from candidate_windows catalog).
DEFAULT_BIT_WIDTHS = (52, 58, 62, 64, 66, 70, 72, 74)
DEFAULT_BIT_MIN = 58
DEFAULT_BIT_MAX = 74


@dataclass(frozen=True)
class ExportTarget:
    slug: str
    label: str
    pubkey: str

    def clip_window(self, window: SearchWindow) -> SearchWindow | None:
        raise NotImplementedError


@dataclass(frozen=True)
class Block1ExportTarget(ExportTarget):
    def clip_window(self, window: SearchWindow) -> SearchWindow | None:
        return window


@dataclass(frozen=True)
class SignerExportTarget(ExportTarget):
    def clip_window(self, window: SearchWindow) -> SearchWindow | None:
        return window


@dataclass(frozen=True)
class Puzzle135ExportTarget(ExportTarget):
    def clip_window(self, window: SearchWindow) -> SearchWindow | None:
        p = get_puzzle(135)
        if not p:
            return None
        lo = max(window.range_min, p.range_min)
        hi = min(window.range_max, p.range_max)
        if lo > hi:
            return None
        return SearchWindow(
            label=window.label,
            range_min=lo,
            range_max=hi,
            center=min(max(window.center, lo), hi),
            source=window.source,
        )


def _targets() -> list[ExportTarget]:
    return [
        Block1ExportTarget("block1", "Block 1 coinbase w", PUBLIC_KEY_COMPRESSED),
        SignerExportTarget("signer", "Aranyn signer d", SIGNER_PUBLIC_KEY),
        Puzzle135ExportTarget("puzzle135", "Puzzle #135", get_puzzle(135).public_key),  # type: ignore[union-attr]
    ]


def _window_bit_width(window: SearchWindow) -> float:
    return window.bits


def _label_slug(label: str) -> str:
    return label.replace("/", "_").replace("±", "pm").replace("#", "")


def gap_windows(
    gap: GapDecodeResult,
    bit_widths: tuple[int, ...] = DEFAULT_BIT_WIDTHS,
) -> list[SearchWindow]:
    """Build centered windows around gap-derived centers."""
    windows: list[SearchWindow] = []
    for label, center in gap.centers:
        c = center % (2**256)  # keep in int range; centered_window clips to N
        for bits in bit_widths:
            windows.append(centered_window(c, bits, f"gap:{label}±{bits}b", f"gap:{label}"))
    return windows


def select_windows(
    *,
    bit_min: int = DEFAULT_BIT_MIN,
    bit_max: int = DEFAULT_BIT_MAX,
    gap_file: Path | str | None = DEFAULT_GAP_FILE,
    include_metadata_centers: bool = True,
    include_gap_windows: bool = True,
    gap_bit_widths: tuple[int, ...] = (40, 48, 58),
) -> tuple[list[SearchWindow], GapDecodeResult | None]:
    """
    Collect metadata + gap windows filtered to [bit_min, bit_max].

    Gap centers use smaller default widths (40/48/58) to keep export count manageable.
    """
    gap: GapDecodeResult | None = None
    pool: list[SearchWindow] = []

    if include_metadata_centers:
        pool.extend(candidate_windows(max_center_bits=bit_max))

    if include_gap_windows and gap_file is not None:
        gap_path = Path(gap_file)
        if gap_path.is_file():
            gap = decode_dp_gaps(gap_path)
            pool.extend(gap_windows(gap, bit_widths=gap_bit_widths))

    filtered: list[SearchWindow] = []
    seen: set[tuple[str, int, int]] = set()
    for w in pool:
        b = _window_bit_width(w)
        if b < bit_min or b > bit_max:
            continue
        key = (w.label, w.range_min, w.range_max)
        if key in seen:
            continue
        seen.add(key)
        filtered.append(w)

    filtered.sort(key=lambda w: (w.bits, w.label))
    return filtered, gap


def _puzzle_target_for(export_target: ExportTarget, window: SearchWindow) -> PuzzleTarget:
    clipped = export_target.clip_window(window)
    if clipped is None:
        raise ValueError(f"window {window.label} does not overlap {export_target.slug}")

    if export_target.slug == "block1":
        return get_block1_target(range_min=clipped.range_min, range_max=clipped.range_max)
    if export_target.slug == "signer":
        return PuzzleTarget(
            number=0,
            range_min=clipped.range_min,
            range_max=clipped.range_max,
            address="1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E",
            hash160="",
            public_key=SIGNER_PUBLIC_KEY,
            private_key="",
            solved=False,
        )
    p = get_puzzle(135)
    assert p and p.public_key
    return PuzzleTarget(
        number=135,
        range_min=clipped.range_min,
        range_max=clipped.range_max,
        address=p.address,
        hash160=p.hash160,
        public_key=p.public_key,
        private_key="",
        solved=False,
    )


def export_reduction_targets(
    out_dir: Path | str = EXPORT_ROOT,
    *,
    bit_min: int = DEFAULT_BIT_MIN,
    bit_max: int = DEFAULT_BIT_MAX,
    gap_file: Path | str | None = DEFAULT_GAP_FILE,
    include_metadata_centers: bool = True,
    include_gap_windows: bool = True,
) -> dict:
    """
    Export RCKangaroo/JeanLucPons configs for Block1, signer, and puzzle #135.

    Layout:
      output/forward/reduction_windows/
        block1/  signer/  puzzle135/
        gap_decode.json
        manifest.json
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    windows, gap = select_windows(
        bit_min=bit_min,
        bit_max=bit_max,
        gap_file=gap_file,
        include_metadata_centers=include_metadata_centers,
        include_gap_windows=include_gap_windows,
    )

    manifest: dict = {
        "bit_min": bit_min,
        "bit_max": bit_max,
        "window_count": len(windows),
        "targets": {},
        "windows": [],
    }

    if gap is not None:
        gap_path = out / "gap_decode.json"
        gap_path.write_text(json.dumps(gap.as_dict(), indent=2))
        manifest["gap_decode"] = str(gap_path)

    for target in _targets():
        target_dir = out / target.slug
        target_dir.mkdir(parents=True, exist_ok=True)
        entries: list[dict] = []

        for i, window in enumerate(windows, 1):
            clipped = target.clip_window(window)
            if clipped is None:
                continue
            slug = _label_slug(clipped.label)
            fname = f"{i:03d}_{slug}.txt"
            try:
                pt = _puzzle_target_for(target, window)
            except ValueError:
                continue
            export_kangaroo_config(pt, target_dir / fname)
            row = {
                "file": str(target_dir / fname),
                "target": target.slug,
                "label": clipped.label,
                "bits": round(clipped.bits, 2),
                "ops_est": f"{kangaroo_ops_estimate(clipped.bits):.2e}",
                "dp_bits": optimal_dp_bits(clipped.width),
                "range_min": hex(clipped.range_min),
                "range_max": hex(clipped.range_max),
                "pubkey": target.pubkey,
                "rckangaroo": (
                    f"./rckangaroo -range {hex(clipped.range_min)} {hex(clipped.range_max)} "
                    f"-pub {target.pubkey}"
                ),
            }
            entries.append(row)
            manifest["windows"].append(row)

        manifest["targets"][target.slug] = {
            "label": target.label,
            "pubkey": target.pubkey,
            "config_count": len(entries),
            "directory": str(target_dir),
        }

        # Per-target plain-text manifest for GPU operators.
        lines = [f"# {target.label} — {bit_min}–{bit_max} bit reduction windows", ""]
        for e in entries:
            lines.append(
                f"{Path(e['file']).name}\n"
                f"  {e['label']}  ~2^{e['bits']}  ops≈{e['ops_est']}  dp_bits={e['dp_bits']}\n"
                f"  {e['rckangaroo']}\n"
            )
        (target_dir / "manifest.txt").write_text("\n".join(lines) + "\n")

    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))

    summary_path = out / "README.txt"
    summary_lines = [
        f"Reduction window export ({bit_min}–{bit_max} bits)",
        f"Windows: {len(windows)}",
        "",
    ]
    for slug, info in manifest["targets"].items():
        summary_lines.append(f"  {slug}: {info['config_count']} configs → {info['directory']}")
    if gap is not None:
        summary_lines.append(f"  gap_decode: {manifest.get('gap_decode')}")
    summary_path.write_text("\n".join(summary_lines) + "\n")

    return manifest
