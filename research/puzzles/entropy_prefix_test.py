#!/usr/bin/env python3
"""Exact prefix-survival tests for variable-width Bitcoin Puzzle generators.

The tested quantity called ``entropy_bits`` is the width of a *single fixed
seed*.  It is not a claim about fresh physical entropy introduced at every
step.  For width e, the exhaustive shell is [2**(e-1), 2**e) (with seed 0 at
e=0), so a seed is tested exactly once across a sweep.

Every model emits an offset r_n in [0, 2**(n-1)); the corresponding candidate
private key is 2**(n-1) + r_n.  Prefix survival is strict: predicted state is
carried forward and a known key is never fed back after a mismatch.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data" / "puzzle_targets.csv"


@dataclass(frozen=True)
class KnownKey:
    index: int
    private_key: int

    @property
    def offset(self) -> int:
        return self.private_key - (1 << (self.index - 1))


@dataclass(frozen=True)
class Model:
    name: str
    description: str
    generate: Callable[[int, int], Iterator[int]]


@dataclass(frozen=True)
class SeedResult:
    model: str
    entropy_bits: int
    seed: int
    matches: int
    last_match: int | None
    first_failure: int | None
    expected: str | None
    predicted: str | None


def load_contiguous_prefix(path: Path, start: int = 1, stop: int | None = None) -> list[KnownKey]:
    """Load the contiguous solved prefix beginning at ``start``.

    An unsolved row ends the experiment.  Skipping it would turn a prefix test
    into a sparse known-point test with a different interpretation.
    """
    by_index: dict[int, int | None] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            index = int(row["bits"])
            raw = row.get("private_key", "").strip()
            by_index[index] = int(raw, 16) if raw else None

    out: list[KnownKey] = []
    index = start
    while stop is None or index <= stop:
        if index not in by_index or by_index[index] is None:
            break
        key = int(by_index[index])
        lo, hi = 1 << (index - 1), (1 << index) - 1
        if not lo <= key <= hi:
            raise ValueError(f"key {index} is outside [{lo:#x}, {hi:#x}]")
        out.append(KnownKey(index, key))
        index += 1
    return out


def seed_shell(entropy_bits: int) -> range:
    if entropy_bits < 0:
        raise ValueError("entropy_bits must be non-negative")
    if entropy_bits == 0:
        return range(1)
    return range(1 << (entropy_bits - 1), 1 << entropy_bits)


def _candidate(index: int, raw: int) -> int:
    width = index - 1
    mask = (1 << width) - 1 if width else 0
    return (1 << width) | (raw & mask)


def _rotl(value: int, shift: int, width: int) -> int:
    if width == 0:
        return 0
    mask = (1 << width) - 1
    shift %= width
    value &= mask
    return ((value << shift) | (value >> ((width - shift) % width))) & mask


def _hash_counter(seed: int, entropy_bits: int) -> Iterator[int]:
    seed_bytes = seed.to_bytes(max(1, (entropy_bits + 7) // 8), "big")
    index = 1
    while True:
        digest = hashlib.sha256(b"btc-puzzle/entropy-v1\x00" + seed_bytes + index.to_bytes(4, "big")).digest()
        yield _candidate(index, int.from_bytes(digest, "big"))
        index += 1


def _lcg(seed: int, _entropy_bits: int, *, multiplier: int, increment: int) -> Iterator[int]:
    state = seed
    index = 1
    while True:
        width = index - 1
        mask = (1 << width) - 1 if width else 0
        state = (multiplier * state + increment) & mask
        yield _candidate(index, state)
        index += 1


def _xorshift(seed: int, _entropy_bits: int) -> Iterator[int]:
    state = seed
    index = 1
    while True:
        width = index - 1
        mask = (1 << width) - 1 if width else 0
        state &= mask
        if width:
            state ^= (state << 13) & mask
            state ^= state >> 7
            state ^= (state << 17) & mask
            state &= mask
        yield _candidate(index, state)
        index += 1


def _pcg_style(seed: int, _entropy_bits: int) -> Iterator[int]:
    """Variable-word LCG followed by an invertible triangular XOR shift."""
    state = seed
    index = 1
    while True:
        width = index - 1
        mask = (1 << width) - 1 if width else 0
        state = (6364136223846793005 * state + 1442695040888963407) & mask
        shift = max(1, width // 3) if width else 1
        output = state ^ (state >> shift)
        yield _candidate(index, output)
        index += 1


def _rotate_xor(seed: int, _entropy_bits: int) -> Iterator[int]:
    state = seed
    index = 1
    while True:
        width = index - 1
        state = _rotl(state, 5, width) ^ seed ^ index
        yield _candidate(index, state)
        index += 1


WORD_BITS = 256
WORD_MASK = (1 << WORD_BITS) - 1


def _lcg256(seed: int, _entropy_bits: int, *, multiplier: int, increment: int) -> Iterator[int]:
    """Generate a complete 32-byte LCG word, then expose only puzzle-visible bits."""
    state = seed & WORD_MASK
    index = 1
    while True:
        state = (multiplier * state + increment) & WORD_MASK
        yield _candidate(index, state)
        index += 1


def _xorshift256(seed: int, _entropy_bits: int) -> Iterator[int]:
    """Run xorshift over a 256-bit state without narrowing it at each puzzle."""
    state = seed & WORD_MASK
    index = 1
    while True:
        state ^= (state << 13) & WORD_MASK
        state ^= state >> 7
        state ^= (state << 17) & WORD_MASK
        state &= WORD_MASK
        yield _candidate(index, state)
        index += 1


def _pcg_style256(seed: int, _entropy_bits: int) -> Iterator[int]:
    """Full-width LCG state with a fixed triangular output permutation."""
    state = seed & WORD_MASK
    index = 1
    while True:
        state = (6364136223846793005 * state + 1442695040888963407) & WORD_MASK
        output = (state ^ (state >> 85) ^ ((state << 43) & WORD_MASK)) & WORD_MASK
        yield _candidate(index, output)
        index += 1


def _rotate_xor256(seed: int, _entropy_bits: int) -> Iterator[int]:
    state = seed & WORD_MASK
    index = 1
    while True:
        state = (_rotl(state, 5, WORD_BITS) ^ seed ^ index) & WORD_MASK
        yield _candidate(index, state)
        index += 1


def model_catalog() -> tuple[Model, ...]:
    return (
        Model("sha256-counter", "SHA256(domain || fixed-width seed || index)", _hash_counter),
        Model("lcg-pcg-constants", "variable-width LCG using PCG multiplier/increment", lambda s, e: _lcg(s, e, multiplier=6364136223846793005, increment=1442695040888963407)),
        Model("lcg-nr-constants", "variable-width LCG using Numerical Recipes constants", lambda s, e: _lcg(s, e, multiplier=1664525, increment=1013904223)),
        Model("xorshift-13-7-17", "variable-width xorshift state transition", _xorshift),
        Model("pcg-style-xorshift", "variable-width LCG plus triangular XOR permutation", _pcg_style),
        Model("rotate5-xor", "variable-width rotate-left/XOR transition", _rotate_xor),
        Model("lcg256-pcg-constants", "32-byte LCG using PCG constants; compare visible bits only", lambda s, e: _lcg256(s, e, multiplier=6364136223846793005, increment=1442695040888963407)),
        Model("lcg256-nr-constants", "32-byte LCG using Numerical Recipes constants; compare visible bits only", lambda s, e: _lcg256(s, e, multiplier=1664525, increment=1013904223)),
        Model("xorshift256-13-7-17", "32-byte xorshift; compare visible bits only", _xorshift256),
        Model("pcg-style256-xorshift", "32-byte LCG/permutation; compare visible bits only", _pcg_style256),
        Model("rotate5-xor256", "32-byte rotate/XOR transition; compare visible bits only", _rotate_xor256),
    )


def score_seed(model: Model, entropy_bits: int, seed: int, keys: list[KnownKey]) -> SeedResult:
    generated = model.generate(seed, entropy_bits)
    matches = 0
    last_match: int | None = None
    for known in keys:
        predicted = next(generated)
        lo, hi = 1 << (known.index - 1), (1 << known.index) - 1
        if not lo <= predicted <= hi:
            raise AssertionError(f"{model.name} emitted an out-of-range key at {known.index}")
        if predicted != known.private_key:
            return SeedResult(
                model.name, entropy_bits, seed, matches, last_match, known.index,
                f"{known.private_key:x}", f"{predicted:x}",
            )
        matches += 1
        last_match = known.index
    return SeedResult(model.name, entropy_bits, seed, matches, last_match, None, None, None)


def sweep(
    keys: list[KnownKey],
    models: Iterable[Model],
    max_entropy_bits: int,
) -> list[SeedResult]:
    """Return the best seed for each (model, exact entropy width)."""
    results: list[SeedResult] = []
    for model in models:
        for entropy_bits in range(max_entropy_bits + 1):
            best: SeedResult | None = None
            for seed in seed_shell(entropy_bits):
                candidate = score_seed(model, entropy_bits, seed, keys)
                if best is None or (candidate.matches, -candidate.seed) > (best.matches, -best.seed):
                    best = candidate
            assert best is not None
            results.append(best)
    return results


def summarize(results: list[SeedResult]) -> list[SeedResult]:
    return sorted(results, key=lambda r: (-r.matches, r.model, r.entropy_bits, r.seed))


def build_report(args: argparse.Namespace) -> dict:
    keys = load_contiguous_prefix(args.data, args.start, args.stop)
    if not keys:
        raise SystemExit("no contiguous solved keys in the selected range")
    catalog = {model.name: model for model in model_catalog()}
    names = args.models or list(catalog)
    unknown = sorted(set(names) - set(catalog))
    if unknown:
        raise SystemExit(f"unknown model(s): {', '.join(unknown)}")
    if args.max_entropy_bits > args.hard_cap:
        raise SystemExit(
            f"--max-entropy-bits {args.max_entropy_bits} exceeds --hard-cap {args.hard_cap}; "
            "raise the cap explicitly after estimating 2^e work"
        )

    started = time.time()
    results = sweep(keys, (catalog[name] for name in names), args.max_entropy_bits)
    runtime = time.time() - started
    ranked = summarize(results)
    return {
        "schema_version": 1,
        "contract": {
            "entropy_semantics": "exact bit width of one fixed exhaustively enumerated seed",
            "arithmetic": "exact Python integers; masking modulo 2^(n-1)",
            "candidate": "k_n = 2^(n-1) + (model_output & (2^(n-1)-1))",
            "survival": "consecutive exact matches from start; stop score at first mismatch",
            "non_claims": [
                "does not test all constants, encodings, generators, or fresh-entropy schedules",
                "bounded failure does not prove the puzzle keys are independent random draws",
                "a short low-index match is expected because early ranges are tiny",
            ],
        },
        "input": {
            "data": str(args.data),
            "start": keys[0].index,
            "stop": keys[-1].index,
            "known_keys": len(keys),
            "max_entropy_bits": args.max_entropy_bits,
            "seeds_tested_per_model": (1 << args.max_entropy_bits),
            "models": names,
        },
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "runtime_seconds": runtime,
        "best_overall": asdict(ranked[0]),
        "best_by_entropy": [asdict(row) for row in results],
    }


def _print_table(report: dict) -> None:
    print("model                    entropy  seed        matches  first failure")
    print("-----------------------  -------  ----------  -------  -------------")
    for row in report["best_by_entropy"]:
        failure = "none" if row["first_failure"] is None else str(row["first_failure"])
        print(f"{row['model']:<23}  {row['entropy_bits']:>7}  {row['seed']:#010x}  {row['matches']:>7}  {failure:>13}")
    best = report["best_overall"]
    print(f"\nBest: {best['model']} seed={best['seed']:#x} "
          f"({best['entropy_bits']} bits), {best['matches']} exact prefix matches")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--stop", type=int, default=None)
    parser.add_argument("--max-entropy-bits", type=int, default=12)
    parser.add_argument("--hard-cap", type=int, default=24, help="explicit safety cap for exponential seed enumeration")
    parser.add_argument("--models", nargs="*", choices=[m.name for m in model_catalog()])
    parser.add_argument("--json", type=Path, help="write the full machine-readable report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build_report(args)
    _print_table(report)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Report: {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
