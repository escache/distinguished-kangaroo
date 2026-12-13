"""Apply every elementary-CA state as a mask to every known puzzle key."""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from .wolfram import load_keys, step

WIDTH = 256
RULES = range(256)
LEVELS = range(1, 257)


def run(keys, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    records = 0
    zeroes = 0
    unchanged = 0
    collisions = Counter()
    per_rule = Counter()
    with gzip.open(output / "masked_keys.jsonl.gz", "wt", encoding="ascii") as stream:
        for rule in RULES:
            for puzzle, key in keys:
                state = key
                for level in LEVELS:
                    state = step(state, rule, WIDTH)
                    masked = key & state
                    stream.write(json.dumps({
                        "puzzle": puzzle,
                        "rule": rule,
                        "level": level,
                        "mask_hex": f"{state:064x}",
                        "key_hex": f"{key:064x}",
                        "result_hex": f"{masked:064x}",
                        "result_int": str(masked),
                    }, separators=(",", ":")) + "\n")
                    records += 1
                    zeroes += masked == 0
                    unchanged += masked == key
                    collisions[masked] += 1
                    per_rule[rule] += masked.bit_count()
    repeated = sum(count - 1 for count in collisions.values() if count > 1)
    report = {
        "operation": "result = known_key AND ca_state",
        "state": "each key is the initial 256-bit CA state",
        "boundary": "periodic ring, MSB first",
        "rules": 256,
        "levels_per_rule": 256,
        "known_keys": len(keys),
        "records": records,
        "zero_results": zeroes,
        "unchanged_results": unchanged,
        "distinct_result_integers": len(collisions),
        "repeated_result_occurrences": repeated,
        "rule_mean_result_one_bits": {
            str(rule): per_rule[rule] / (len(keys) * 256) for rule in RULES
        },
        "interpretation": "Every emitted result is a deterministic transformed key, not a recovered unknown key. The sweep is descriptive and does not establish a key-generation rule.",
    }
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    run(load_keys(root / "data/puzzle_targets.csv"), args.output)


if __name__ == "__main__":
    main()
