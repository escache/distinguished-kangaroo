"""Explore key-injected CA dynamics; no unknown-key prediction is performed."""

import argparse
import gzip
import json
import random
from pathlib import Path

from .wolfram import load_keys, step

OPERATIONS = ("plain", "xor", "add", "rotate_xor")
CHECKPOINTS = (1, 4, 16)


def advance(state, key, rule, operation, width=256):
    state = step(state, rule, width)
    mask = (1 << width) - 1
    if operation == "plain":
        return state
    if operation == "xor":
        return state ^ key
    if operation == "add":
        return (state + key) & mask
    if operation == "rotate_xor":
        return (((state << 1) & mask) | (state >> (width - 1))) ^ key
    raise ValueError("unknown operation")


def run(keys, output, seed=20260909, replicas=3):
    rng = random.Random(seed)
    # Each control corpus preserves the original bit lengths and leading ones.
    corpora = [keys] + [[(bits, (1 << (bits - 1)) | rng.getrandbits(bits - 1))
                        for bits, _ in keys] for _ in range(replicas)]
    records = []
    outcome_count = 0
    with gzip.open(output / "outcomes.jsonl.gz", "wt", encoding="ascii") as stream:
        for rule in range(256):
            for operation in OPERATIONS:
                metrics = {generation: [] for generation in CHECKPOINTS}
                for corpus_id, corpus in enumerate(corpora):
                    states = [key for _, key in corpus]
                    for generation in range(1, max(CHECKPOINTS) + 1):
                        states = [advance(state, key, rule, operation)
                                  for state, (_, key) in zip(states, corpus, strict=True)]
                        if generation not in CHECKPOINTS:
                            continue
                        metrics[generation].append({
                            "mean_ones": sum(s.bit_count() for s in states) / len(states),
                            "mean_distance": sum((s ^ key).bit_count() for s, (_, key)
                                                 in zip(states, corpus, strict=True)) / len(states),
                            "returns": sum(s == key for s, (_, key)
                                           in zip(states, corpus, strict=True)),
                            "unique_states": len(set(states)),
                        })
                        for state, (bits, key) in zip(states, corpus, strict=True):
                            stream.write(json.dumps({"rule": rule, "operation": operation,
                                "generation": generation, "corpus": corpus_id,
                                "bits": bits, "input": f"{key:064x}", "state": f"{state:064x}"},
                                separators=(",", ":")) + "\n")
                            outcome_count += 1
                for generation, groups in metrics.items():
                    control_mean = sum(g["mean_distance"] for g in groups[1:]) / replicas
                    records.append({"rule": rule, "operation": operation,
                        "generation": generation, "known": groups[0], "controls": groups[1:],
                        "distance_difference": groups[0]["mean_distance"] - control_mean})
            if rule % 64 == 63:
                print(f"Completed rules 0-{rule}", flush=True)
    report = {"seed": seed, "control_replicas": replicas, "keys": len(keys),
        "width": 256, "checkpoints": CHECKPOINTS, "operations": OPERATIONS,
        "initial_state": "key", "injection": "same key after every CA step",
        "rotation": "left by one bit on the 256-bit ring before XOR",
        "outcome_count": outcome_count, "configurations": len(records),
        "interpretation": "Exploratory descriptive comparison, no holdout or significance test. "
            "Zero padding and known leading bits also occur in controls. "
            "Returns to an input key are not recovered keys.",
        "largest_distance_differences": sorted(records,
            key=lambda r: abs(r["distance_difference"]), reverse=True)[:10],
        "records": records}
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items()
                      if k not in ("records", "largest_distance_differences")}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    keys = load_keys(Path(__file__).resolve().parents[1] / "data/puzzle_targets.csv")
    run(keys, args.output)


if __name__ == "__main__":
    main()
