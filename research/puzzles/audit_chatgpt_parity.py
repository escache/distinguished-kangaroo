#!/usr/bin/env python3
"""Reproduce and selection-adjust the ChatGPT mixed-radix parity claim.

Fixed claim (transition n -> n+1): with d2 = floor(k_n / 6) mod 5,
predict k_(n+1) odd exactly when d2 == 0.  The family-wise audit compares it
with every equality split of the 2,3,5,7 mixed-radix digits, allowing either
prediction polarity.  This is a bounded audit of that named family, not a
correction for every model explored throughout the conversation history.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import random
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data" / "puzzle_targets.csv"


def load_known(path: Path) -> dict[int, int]:
    keys: dict[int, int] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            n = int(row["bits"])
            raw = row.get("private_key", "").strip()
            if raw:
                keys[n] = int(raw, 16)
    return keys


def load_prefix(path: Path, stop: int = 70) -> list[int]:
    keys = load_known(path)
    expected = list(range(1, stop + 1))
    if [n for n in expected if n in keys] != expected:
        raise ValueError(f"expected contiguous solved keys 1..{stop}")
    return [keys[n] for n in expected]


def mixed_digits(value: int) -> tuple[int, int, int, int]:
    digits: list[int] = []
    for base in (2, 3, 5, 7):
        digits.append(value % base)
        value //= base
    return tuple(digits)  # type: ignore[return-value]


def binomial_upper(n: int, hits: int) -> float:
    return sum(math.comb(n, j) for j in range(hits, n + 1)) / (1 << n)


def candidate_predictions(keys: list[int]) -> list[tuple[str, list[int]]]:
    features = [mixed_digits(k) for k in keys[:-1]]
    candidates: list[tuple[str, list[int]]] = []
    for digit_index, base in enumerate((2, 3, 5, 7)):
        for value in range(base):
            equal = [int(row[digit_index] == value) for row in features]
            candidates.append((f"d{digit_index}=={value}:odd", equal))
            candidates.append((f"d{digit_index}=={value}:even", [1 - x for x in equal]))
    return candidates


def run(data: Path, permutations: int, seed: int) -> dict:
    keys = load_prefix(data)
    known = load_known(data)
    actual = [k & 1 for k in keys[1:]]  # 1 means odd
    candidates = candidate_predictions(keys)
    scores = [(name, sum(p == y for p, y in zip(pred, actual)))
              for name, pred in candidates]
    scores.sort(key=lambda row: (-row[1], row[0]))

    fixed_name = "d2==0:odd"
    fixed_predictions = dict(candidates)[fixed_name]
    fixed_hits = sum(p == y for p, y in zip(fixed_predictions, actual))
    first_hits = sum(p == y for p, y in zip(fixed_predictions[:40], actual[:40]))
    last_hits = sum(p == y for p, y in zip(fixed_predictions[40:], actual[40:]))

    sparse_pairs = []
    for n in range(70, 131, 5):
        if n not in known or n + 5 not in known:
            continue
        d2 = mixed_digits(known[n])[2]
        predicted = 1 if d2 == 0 else 0
        observed = known[n + 5] & 1
        sparse_pairs.append({
            "from": n,
            "to": n + 5,
            "d2": d2,
            "predicted_parity": "odd" if predicted else "even",
            "observed_parity": "odd" if observed else "even",
            "hit": predicted == observed,
        })
    sparse_hits = sum(row["hit"] for row in sparse_pairs)

    rng = random.Random(seed)
    exceed_fixed = 0
    max_histogram: dict[int, int] = {}
    for _ in range(permutations):
        shuffled = actual.copy()
        rng.shuffle(shuffled)
        maximum = max(sum(p == y for p, y in zip(pred, shuffled))
                      for _, pred in candidates)
        max_histogram[maximum] = max_histogram.get(maximum, 0) + 1
        if maximum >= fixed_hits:
            exceed_fixed += 1

    return {
        "schema_version": 1,
        "contract": {
            "claim": "predict next key odd iff floor(current_key/6) mod 5 == 0",
            "arithmetic": "exact integers",
            "transitions": "1->2 through 69->70",
            "audit_family": "all digit==value splits for 2,3,5,7 mixed-radix digits, both polarities",
            "null": "permute the observed next-parity labels; report maximum family score",
            "non_claims": [
                "does not correct for every hypothesis explored in the full chat history",
                "does not establish dependence or justify excluding odd puzzle-71 candidates",
                "does not test the unknown puzzle-71 key",
                "the sparse gap-5 association is not an iteration of the one-step rule because intermediate keys are unknown",
            ],
        },
        "input": {
            "data": str(data),
            "sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
            "transitions": len(actual),
            "permutations": permutations,
            "random_seed": seed,
            "python": platform.python_version(),
        },
        "fixed_rule": {
            "hits": fixed_hits,
            "total": len(actual),
            "accuracy": fixed_hits / len(actual),
            "one_sided_binomial_p_unadjusted": binomial_upper(len(actual), fixed_hits),
            "first_40_hits": first_hits,
            "last_29_hits": last_hits,
            "familywise_permutation_p": (exceed_fixed + 1) / (permutations + 1),
        },
        "exploratory_gap5_after_70": {
            "hits": sparse_hits,
            "total": len(sparse_pairs),
            "accuracy": sparse_hits / len(sparse_pairs),
            "one_sided_binomial_p_unadjusted": binomial_upper(len(sparse_pairs), sparse_hits),
            "pairs": sparse_pairs,
        },
        "family": {
            "candidate_count": len(candidates),
            "best": [{"rule": name, "hits": hits, "accuracy": hits / len(actual)}
                     for name, hits in scores[:10]],
            "null_max_score_histogram": {str(k): v for k, v in sorted(max_histogram.items())},
        },
        "puzzle_70": {
            "key_hex": hex(keys[-1]),
            "digits": mixed_digits(keys[-1]),
            "fixed_rule_prediction_for_71": "even",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--permutations", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=0xD2)
    parser.add_argument("--json", type=Path,
                        default=ROOT / "output" / "chatgpt_parity_audit.json")
    args = parser.parse_args()
    started = time.time()
    report = run(args.data, args.permutations, args.seed)
    report["runtime_seconds"] = time.time() - started
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    fixed = report["fixed_rule"]
    print(f"fixed={fixed['hits']}/{fixed['total']} ({fixed['accuracy']:.2%})")
    print(f"unadjusted_p={fixed['one_sided_binomial_p_unadjusted']:.8g}")
    print(f"familywise_p={fixed['familywise_permutation_p']:.8g}")
    print(f"split={fixed['first_40_hits']}/40, {fixed['last_29_hits']}/29")
    gap5 = report["exploratory_gap5_after_70"]
    print(f"gap5_after70={gap5['hits']}/{gap5['total']} "
          f"(unadjusted_p={gap5['one_sided_binomial_p_unadjusted']:.8g})")
    print(f"best={report['family']['best'][0]}")
    print(f"report={args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
