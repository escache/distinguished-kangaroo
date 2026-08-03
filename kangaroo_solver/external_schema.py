"""Validate external oracle-slot datasets against C-Theory decomposition."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ctheory import d1_kangaroo_required_ops, decompose_full, s3_deterministic
from .slot_scaling import actual_min_search_ops_bits

SLOT_REQUIRED_KEYS = ("r1", "c1", "d1", "r2", "c2", "gamma3", "delta2")
ENTRY_REQUIRED_KEYS = (
    "n",
    "k_hex",
    "instant_oracle_slot",
    "s3_formula",
    "min_search_ops_bits_if_slot_known",
)


@dataclass
class SlotValidationResult:
    ok: bool
    n: int | None = None
    k_hex: str | None = None
    errors: list[str] = field(default_factory=list)

    def message(self) -> str:
        head = f"n={self.n} k={self.k_hex}" if self.n is not None else "entry"
        if self.ok:
            return f"{head}: OK"
        return f"{head}: FAIL — " + "; ".join(self.errors)


def _parse_k_hex(k_hex: str) -> int:
    text = k_hex.strip()
    if text.startswith("0x") or text.startswith("0X"):
        text = text[2:]
    return int(text, 16)


def _slot_matches_decomp(slot: dict[str, Any], d) -> list[str]:
    errors: list[str] = []
    mapping = {
        "r1": d.r1,
        "c1": d.c1,
        "d1": d.d1,
        "r2": d.r2,
        "c2": d.c2,
        "gamma3": d.g3,
        "delta2": d.delta2,
    }
    for key, expected in mapping.items():
        if slot.get(key) != expected:
            errors.append(f"instant_oracle_slot.{key}: got {slot.get(key)}, want {expected}")
    return errors


def _min_bits_matches(r1: int, reported: Any) -> tuple[bool, str | None]:
    expected = actual_min_search_ops_bits(r1)
    req = d1_kangaroo_required_ops(r1)
    if isinstance(reported, bool) or reported is None:
        return False, "min_search_ops_bits_if_slot_known must be numeric"
    try:
        value = float(reported)
    except (TypeError, ValueError):
        return False, f"min_search_ops_bits_if_slot_known not numeric: {reported!r}"

    if value == int(value) and abs(value - round(value)) < 1e-9:
        int_val = int(value)
        floor_bits = math.floor(expected)
        ceil_bits = math.ceil(expected)
        if abs(int_val - floor_bits) <= 1 or abs(int_val - ceil_bits) <= 1:
            return True, None
        return (
            False,
            f"min_search_ops_bits_if_slot_known integer {int_val} not within ±1 of "
            f"floor/ceil(log2({req})) = {floor_bits}/{ceil_bits}",
        )

    if abs(expected - value) <= 0.02:
        return True, None
    return (
        False,
        f"min_search_ops_bits_if_slot_known {value} vs log2(required_ops)={expected:.4f}",
    )


def validate_external_slot(entry: dict[str, Any]) -> bool:
    """Return True when entry matches decomposition and post-slot cost model."""
    return validate_external_slot_detailed(entry).ok


def validate_external_slot_detailed(entry: dict[str, Any]) -> SlotValidationResult:
    result = SlotValidationResult(ok=False)
    missing = [k for k in ENTRY_REQUIRED_KEYS if k not in entry]
    if missing:
        result.errors.append(f"missing keys: {', '.join(missing)}")
        return result

    result.n = int(entry["n"])
    result.k_hex = str(entry["k_hex"])

    slot = entry["instant_oracle_slot"]
    if not isinstance(slot, dict):
        result.errors.append("instant_oracle_slot must be an object")
        return result

    slot_missing = [k for k in SLOT_REQUIRED_KEYS if k not in slot]
    if slot_missing:
        result.errors.append(f"instant_oracle_slot missing: {', '.join(slot_missing)}")
        return result

    try:
        k = _parse_k_hex(result.k_hex)
    except ValueError as exc:
        result.errors.append(f"invalid k_hex: {exc}")
        return result

    d = decompose_full(k)
    result.errors.extend(_slot_matches_decomp(slot, d))

    s3_expected = s3_deterministic(result.n)
    if entry["s3_formula"] != s3_expected:
        result.errors.append(
            f"s3_formula: got {entry['s3_formula']}, want anchor {s3_expected}"
        )

    ok_bits, bits_err = _min_bits_matches(slot["r1"], entry["min_search_ops_bits_if_slot_known"])
    if not ok_bits and bits_err:
        result.errors.append(bits_err)

    result.ok = not result.errors
    return result


def load_external_dataset(path: Path | str) -> list[dict[str, Any]]:
    raw = json.loads(Path(path).read_text())
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict) and "entries" in raw:
        entries = raw["entries"]
        if isinstance(entries, list):
            return entries
    raise ValueError("JSON must be a list of entries or {\"entries\": [...]}")


def validate_external_dataset(path: Path | str) -> list[SlotValidationResult]:
    return [validate_external_slot_detailed(e) for e in load_external_dataset(path)]
