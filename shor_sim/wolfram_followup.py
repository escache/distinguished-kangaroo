"""Validate saved Rule 185 outcomes and investigate padding and low-bit effects."""

import argparse
import csv
import gzip
import json
import random
from pathlib import Path

from .wolfram import load_keys
from .wolfram_mix import advance


def reference(state, key):
    cells = [int(c) for c in f"{state:0256b}"]
    result = 0
    for i, center in enumerate(cells):
        index = 4 * cells[(i - 1) % 256] + 2 * center + cells[(i + 1) % 256]
        result = (result << 1) | ((185 >> index) & 1)
    return (result + key) % (1 << 256)


def measure(key, bits):
    state = key
    for _ in range(4):
        state = advance(state, key, 185, "add")
    difference = state ^ key
    payload = (difference & ((1 << bits) - 1)).bit_count()
    return state, (difference.bit_count(), payload, difference.bit_count() - payload)


def run(output, replicas=1000):
    root = Path(__file__).resolve().parents[1]
    keys = load_keys(root / "data/puzzle_targets.csv")
    selected = {}
    count = 0
    with gzip.open(root / "output/wolfram-mix-001/outcomes.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            count += 1
            if (row["rule"], row["operation"], row["generation"], row["corpus"]) == (185, "add", 4, 0):
                if row["bits"] in selected:
                    raise ValueError("duplicate saved outcome")
                selected[row["bits"]] = row
    if count != 1019904 or len(selected) != len(keys):
        raise ValueError("incomplete saved outcomes")
    observations = []
    with (output / "known_key_steps.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["puzzle", "generation", "input_hex", "state_hex", "changed_bits", "within_key_width", "in_padding"])
        for bits, key in keys:
            state = key
            for generation in range(1, 5):
                expected = reference(state, key)
                state = advance(state, key, 185, "add")
                if state != expected:
                    raise ValueError("cellwise reference disagrees")
                diff = state ^ key
                payload = (diff & ((1 << bits) - 1)).bit_count()
                writer.writerow([bits, generation, f"{key:064x}", f"{state:064x}", diff.bit_count(), payload, diff.bit_count() - payload])
            row = selected[bits]
            if int(row["input"], 16) != key or int(row["state"], 16) != state:
                raise ValueError("saved outcome differs from recomputation")
            observations.append(measure(key, bits)[1])
    means = [sum(values[i] for values in observations) / len(keys) for i in range(3)]
    rng = random.Random(20260910)
    controls = {}
    for mode in ("same_bit_length", "same_bit_length_and_low_four_bits"):
        samples = []
        for _ in range(replicas):
            values = []
            for bits, key in keys:
                candidate = (1 << (bits - 1)) | rng.getrandbits(bits - 1)
                if mode.endswith("low_four_bits"):
                    mask = (1 << min(4, bits - 1)) - 1
                    candidate = (candidate & ~mask) | (key & mask)
                values.append(measure(candidate, bits)[1])
            samples.append([sum(v[i] for v in values) / len(keys) for i in range(3)])
        controls[mode] = {}
        for i, metric in enumerate(("all_256_bits", "within_key_width", "padding")):
            ordered = sorted(v[i] for v in samples)
            controls[mode][metric] = {
                "observed": means[i], "control_mean": sum(ordered) / replicas,
                "control_2_5_percentile": ordered[int(0.025 * (replicas - 1))],
                "control_97_5_percentile": ordered[int(0.975 * (replicas - 1))],
                "replicas_at_or_below_observed": sum(v <= means[i] for v in ordered)}
        controls[mode]["replica_means"] = samples
    report = {"rule": 185, "operation": "add key modulo 2^256 after each CA step",
        "steps": 4, "known_keys": len(keys), "archive_rows_validated_as_json": count,
        "known_outcomes_recomputed": len(keys), "independent_step_checks": 4 * len(keys),
        "seed": 20260910, "replicas_per_control": replicas,
        "interpretation": "Exploratory follow-up of a configuration selected from 3072. "
            "Fresh controls do not make the known keys a held-out dataset. Percentiles are "
            "descriptive null ranges, not selection-adjusted significance. Low-bit matching "
            "tests whether a low-bit distribution helps explain the difference; not causation or key recovery.",
        "controls": controls}
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({**report, "controls": {mode: {k: v for k, v in data.items() if k != "replica_means"}
                                             for mode, data in controls.items()}}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)
