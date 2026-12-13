#!/usr/bin/env python3
"""Algebraic and sparse-holdout tests for full-width puzzle generators.

This complements ``entropy_prefix_test.py``.  It tests the complete 256-bit
seed space for the fixed xorshift/LCG models by using their algebraic
structure, and evaluates previously selected brute-force seeds at every known
solved puzzle rather than only the contiguous prefix.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from research.puzzles.entropy_prefix_test import Model, model_catalog

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data" / "puzzle_targets.csv"
DEFAULT_SEEDS = ROOT / "output" / "entropy_prefix_32byte_20bit_report.json"
MASK256 = (1 << 256) - 1


@dataclass(frozen=True)
class KnownKey:
    index: int
    key: int

    @property
    def width(self) -> int:
        return self.index - 1

    @property
    def offset(self) -> int:
        return self.key - (1 << self.width)


def load_known(path: Path) -> list[KnownKey]:
    rows: list[KnownKey] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            raw = row.get("private_key", "").strip()
            if raw:
                rows.append(KnownKey(int(row["bits"]), int(raw, 16)))
    return sorted(rows, key=lambda row: row.index)


def matching_low_bits(left: int, right: int, width: int) -> int:
    if width == 0:
        return 0
    difference = (left ^ right) & ((1 << width) - 1)
    if difference == 0:
        return width
    return (difference & -difference).bit_length() - 1


def sparse_score(model: Model, seed: int, entropy_bits: int, keys: list[KnownKey]) -> dict:
    wanted = {row.index: row for row in keys}
    generated = model.generate(seed, entropy_bits)
    exact: list[int] = []
    observations: list[dict] = []
    matched_bits = 0
    total_bits = 0
    for index in range(1, max(wanted) + 1):
        predicted = next(generated)
        known = wanted.get(index)
        if known is None:
            continue
        suffix = matching_low_bits(predicted, known.key, known.width)
        hit = predicted == known.key
        if hit:
            exact.append(index)
        matched_bits += suffix
        total_bits += known.width
        observations.append({"index": index, "exact": hit, "matching_low_bits": suffix})
    return {
        "model": model.name,
        "seed": seed,
        "entropy_bits": entropy_bits,
        "exact_indices": exact,
        "exact_count": len(exact),
        "known_count": len(keys),
        "matching_low_bits_sum": matched_bits,
        "visible_bits_total": total_bits,
        "observations": observations,
    }


def selected_seed_scores(report_path: Path, keys: list[KnownKey]) -> list[dict]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    catalog = {model.name: model for model in model_catalog()}
    # One best seed per model across every searched entropy shell.
    selected: dict[str, dict] = {}
    for row in report["best_by_entropy"]:
        old = selected.get(row["model"])
        if old is None or (row["matches"], -row["seed"]) > (old["matches"], -old["seed"]):
            selected[row["model"]] = row
    return [
        sparse_score(catalog[name], row["seed"], row["entropy_bits"], keys)
        for name, row in sorted(selected.items())
    ]


def lcg_seed_constraint(keys: list[KnownKey], multiplier: int, increment: int, name: str) -> dict:
    """Intersect exact seed congruences implied by all visible LCG outputs."""
    state_constant = 0
    state_multiplier = 1
    constrained_bits = 0
    residue = 0
    checked: list[int] = []
    for index in range(1, max(row.index for row in keys) + 1):
        state_multiplier = (multiplier * state_multiplier) & MASK256
        state_constant = (multiplier * state_constant + increment) & MASK256
        known = next((row for row in keys if row.index == index), None)
        if known is None or known.width == 0:
            continue
        modulus = 1 << known.width
        inverse = pow(state_multiplier, -1, modulus)
        implied = ((known.offset - state_constant) * inverse) % modulus
        overlap = min(constrained_bits, known.width)
        if overlap and ((implied ^ residue) & ((1 << overlap) - 1)):
            return {
                "model": name,
                "consistent": False,
                "first_inconsistent_index": index,
                "checked_indices": checked,
                "constrained_seed_bits_before_failure": constrained_bits,
                "prior_seed_residue_hex": hex(residue),
                "implied_seed_residue_hex": hex(implied),
            }
        if known.width > constrained_bits:
            constrained_bits = known.width
            residue = implied
        checked.append(index)
    return {
        "model": name,
        "consistent": True,
        "first_inconsistent_index": None,
        "checked_indices": checked,
        "constrained_seed_bits": constrained_bits,
        "seed_residue_hex": hex(residue),
    }


def _symbolic_xorshift(state: list[int]) -> list[int]:
    def left(values: list[int], amount: int) -> list[int]:
        return [0] * amount + values[: 256 - amount]
    def right(values: list[int], amount: int) -> list[int]:
        return values[amount:] + [0] * amount
    state = [a ^ b for a, b in zip(state, left(state, 13))]
    state = [a ^ b for a, b in zip(state, right(state, 7))]
    return [a ^ b for a, b in zip(state, left(state, 17))]


def gf2_add(equation: int, pivots: dict[int, int]) -> bool:
    """Insert augmented equation; return False exactly on inconsistency."""
    while equation >> 1:
        variable = (equation >> 1).bit_length() - 1
        pivot = pivots.get(variable)
        if pivot is None:
            pivots[variable] = equation
            return True
        equation ^= pivot
    return (equation & 1) == 0


def xorshift_seed_constraints(keys: list[KnownKey]) -> dict:
    """Test existence of any 256-bit seed satisfying every visible output bit."""
    known = {row.index: row for row in keys}
    # Each symbolic state bit is a bitset of seed coefficients. Bit i of the
    # integer corresponds to seed bit i; list order is LSB first.
    state = [1 << bit for bit in range(256)]
    pivots: dict[int, int] = {}
    equations = 0
    checked: list[int] = []
    for index in range(1, max(known) + 1):
        state = _symbolic_xorshift(state)
        row = known.get(index)
        if row is None:
            continue
        for bit in range(row.width):
            rhs = (row.offset >> bit) & 1
            equation = (state[bit] << 1) | rhs
            equations += 1
            if not gf2_add(equation, pivots):
                return {
                    "model": "xorshift256-13-7-17",
                    "consistent": False,
                    "first_inconsistent_index": index,
                    "first_inconsistent_bit": bit,
                    "checked_indices": checked,
                    "equations_processed": equations,
                    "rank_before_failure": len(pivots),
                }
        checked.append(index)
    return {
        "model": "xorshift256-13-7-17",
        "consistent": True,
        "checked_indices": checked,
        "equations_processed": equations,
        "rank": len(pivots),
        "free_seed_bits": 256 - len(pivots),
    }


def run(data: Path, seeds_report: Path) -> dict:
    keys = load_known(data)
    started = time.time()
    results = {
        "schema_version": 1,
        "contract": {
            "raw_word_bits": 256,
            "visible_bits_at_index_n": "low n-1 bits; range bit is forced",
            "known_indices": [row.index for row in keys],
            "non_claims": [
                "fixed constants and one xorshift transition are not exhaustive generator families",
                "sparse scores of seeds selected on puzzles 1..70 are descriptive, not fresh holdout p-values",
            ],
        },
        "selected_seed_sparse_scores": selected_seed_scores(seeds_report, keys),
        "whole_seed_space_constraints": [
            xorshift_seed_constraints(keys),
            lcg_seed_constraint(keys, 6364136223846793005, 1442695040888963407, "lcg256-pcg-constants"),
            lcg_seed_constraint(keys, 1664525, 1013904223, "lcg256-nr-constants"),
        ],
    }
    results["runtime_seconds"] = time.time() - started
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--seeds-report", type=Path, default=DEFAULT_SEEDS)
    parser.add_argument("--json", type=Path, default=ROOT / "output" / "fullwidth_constraint_report.json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = run(args.data, args.seeds_report)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for row in report["selected_seed_sparse_scores"]:
        later = [index for index in row["exact_indices"] if index > 70]
        print(f"{row['model']}: exact={row['exact_indices']} later={later} "
              f"suffix_bits={row['matching_low_bits_sum']}/{row['visible_bits_total']}")
    for row in report["whole_seed_space_constraints"]:
        print(f"{row['model']}: consistent={row['consistent']} "
              f"first_inconsistent_index={row.get('first_inconsistent_index')}")
    print(f"Report: {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
