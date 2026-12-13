"""Bounded elementary cellular-automaton experiments on solved puzzle data.

Rule convention: https://mathworld.wolfram.com/ElementaryCellularAutomaton.html
Cells are displayed most-significant bit first, with periodic boundaries.
This is an empirical generator test, not quantum order finding.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def step(state: int, rule: int, width: int = 256) -> int:
    """Update a ring using output bit (rule >> (4*left+2*center+right)) & 1."""
    if width < 1 or not 0 <= rule <= 255 or not 0 <= state < 1 << width:
        raise ValueError("invalid width, rule, or state")
    mask = (1 << width) - 1
    left = (state >> 1) | ((state & 1) << (width - 1))
    right = ((state << 1) & mask) | (state >> (width - 1))
    result = 0
    for neighborhood in range(8):
        if (rule >> neighborhood) & 1:
            result |= ((left if neighborhood & 4 else left ^ mask)
                       & (state if neighborhood & 2 else state ^ mask)
                       & (right if neighborhood & 1 else right ^ mask))
    return result


def load_keys(path: Path) -> list[tuple[int, int]]:
    keys = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            value = row.get("private_key", "").strip()
            if not value:
                continue
            bits, key = int(row["bits"]), int(value, 16)
            if not 1 <= bits <= 256 or not 1 << (bits - 1) <= key < 1 << bits:
                raise ValueError("key outside declared puzzle bit range")
            if bits in keys:
                raise ValueError("duplicate puzzle number")
            keys[bits] = key
    return sorted(keys.items())


def score(predictions: list[int], keys: list[tuple[int, int]]) -> dict:
    total = sum(bits - 1 for bits, _ in keys)
    matches = sum(bits - 1 - ((prediction ^ key) & ((1 << (bits - 1)) - 1)).bit_count()
                  for prediction, (bits, key) in zip(predictions, keys, strict=True))
    return {"matching_bits": matches, "tested_bits": total,
            "accuracy": matches / total if total else None,
            "exact_puzzles": [bits for prediction, (bits, key)
                              in zip(predictions, keys, strict=True) if prediction == key]}


def experiment(keys: list[tuple[int, int]]) -> dict:
    # The fixed leading one is known from the puzzle number and is never scored.
    keys = [(bits, key) for bits, key in keys if bits > 1]
    if len(keys) < 4:
        raise ValueError("at least four nontrivial solved puzzles required")
    split = 3 * len(keys) // 4
    generations = (1, 2, 4, 8, 16, 32, 64, 128, 256)
    models = []
    for rule in range(256):
        states = [bits for bits, _ in keys]
        for generation in range(1, 257):
            states = [step(state, rule) for state in states]
            if generation not in generations:
                continue
            predictions = [(state & ((1 << (bits - 1)) - 1)) | (1 << (bits - 1))
                           for state, (bits, _) in zip(states, keys, strict=True)]
            models.append({"rule": rule, "generation": generation,
                           "train": score(predictions[:split], keys[:split]),
                           "holdout": score(predictions[split:], keys[split:])})
    winner = max(models, key=lambda model: model["train"]["matching_bits"])
    baseline = [1 << (bits - 1) for bits, _ in keys]
    return {"convention": "256-cell ring, MSB first, seed=puzzle number, low-bit readout",
            "selection": "highest training bit accuracy; ties use lowest rule then generation",
            "exclusions": "unknown keys and puzzle 1; fixed leading bit excluded from score",
            "non_claims": "Does not test all seeds/readouts or establish key recovery or Shor speedup",
            "train_puzzles": [bits for bits, _ in keys[:split]],
            "holdout_puzzles": [bits for bits, _ in keys[split:]],
            "models_tested": len(models), "selected": winner,
            "zero_payload_baseline": {"train": score(baseline[:split], keys[:split]),
                                      "holdout": score(baseline[split:], keys[split:])},
            "fair_random_expected_bit_accuracy": 0.5, "models": models}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=Path(__file__).resolve().parents[1] / "data/puzzle_targets.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = experiment(load_keys(args.csv))
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "models"}, indent=2))


if __name__ == "__main__":
    main()
