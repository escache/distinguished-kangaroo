#!/usr/bin/env python3
"""Creator-method oracle for the Bitcoin puzzle private keys.

Hypothesis under test
---------------------
"The puzzle was created quickly, so the keys must come from a fast deterministic
generator. With the first 70 solutions we should be able to recover the generator
parameters and then reproduce every later key instantly."

This script treats every *known* private key as an oracle and asks, for a catalog
of fast deterministic generators:

  * Can free parameters be fit so the generator reproduces keys 1..70 exactly?
  * If so, do those same parameters also reproduce the later known keys
    (75, 80, ..., 130)?
  * If not, what does the data look like statistically (uniform-random null)?

It also restates, with the concrete pubkey / hash160 columns from
``data/puzzle_targets.csv``, which information enables a kangaroo collision
search and which does not.

What this is NOT
----------------
Finding a generator that fits 1..70 and predicts 75..130 would be a genuine
break. As of this writing, no generator in the catalog does that -- which is
itself evidence: "created quickly" is perfectly compatible with *independent*
uniform draws in each range ``[2**(n-1), 2**n)``, which is still "fast"
(160 calls to a CSPRNG) but gives *no shared chain* to recover.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import statistics
import struct
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "data" / "puzzle_targets.csv"


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Puzzle:
    bits: int
    range_min: int
    range_max: int
    address: str
    hash160: str
    public_key: str
    private_key: int | None

    @property
    def width(self) -> int:
        return self.range_max - self.range_min + 1

    @property
    def solved(self) -> bool:
        return self.private_key is not None

    @property
    def has_pubkey(self) -> bool:
        return bool(self.public_key)

    def in_range(self, k: int) -> bool:
        return self.range_min <= k <= self.range_max

    def position(self) -> float | None:
        """Normalized location of the key inside its range, in [0, 1)."""
        if self.private_key is None:
            return None
        return (self.private_key - self.range_min) / self.width


def load_puzzles(path: Path = CSV_PATH) -> list[Puzzle]:
    out: list[Puzzle] = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            pk = row.get("private_key", "").strip()
            out.append(
                Puzzle(
                    bits=int(row["bits"]),
                    range_min=int(row["range_min"], 16),
                    range_max=int(row["range_max"], 16),
                    address=row["address"],
                    hash160=row["hash160_compressed"].lower(),
                    public_key=row.get("public_key", "").strip(),
                    private_key=int(pk, 16) if pk else None,
                )
            )
    return out


# --------------------------------------------------------------------------- #
# Generator catalog
# --------------------------------------------------------------------------- #
def _sha256(*parts: bytes | int) -> bytes:
    h = hashlib.sha256()
    for p in parts:
        if isinstance(p, int):
            nbytes = max(1, (p.bit_length() + 7) // 8)
            h.update(p.to_bytes(nbytes, "big"))
        else:
            h.update(p)
    return h.digest()


def _to_range(digest_int: int, puz: Puzzle) -> int:
    return puz.range_min + (digest_int % puz.width)


@dataclass
class FitResult:
    name: str
    description: str
    params: dict
    matched: list[int]          # puzzle bit-lengths that matched exactly
    mismatched: list[int]       # known keys that did NOT match
    predicted: dict[int, int] = field(default_factory=dict)  # n -> predicted key

    @property
    def n_matched(self) -> int:
        return len(self.matched)

    @property
    def n_known(self) -> int:
        return self.n_matched + len(self.mismatched)

    @property
    def perfect(self) -> bool:
        return self.n_known > 0 and not self.mismatched


def gen_hash_n(puzzles: list[Puzzle], *, algo: str = "sha256") -> FitResult:
    """k_n = range_min + H(n) mod width. Zero free parameters."""
    matched, mismatched, predicted = [], [], {}
    for p in puzzles:
        if not p.solved:
            continue
        if algo == "sha256":
            d = int.from_bytes(_sha256(p.bits), "big")
        elif algo == "sha256_le4":
            d = int.from_bytes(hashlib.sha256(struct.pack("<I", p.bits)).digest(), "big")
        elif algo == "sha256_be4":
            d = int.from_bytes(hashlib.sha256(struct.pack(">I", p.bits)).digest(), "big")
        else:
            raise ValueError(algo)
        cand = _to_range(d, p)
        predicted[p.bits] = cand
        (matched if cand == p.private_key else mismatched).append(p.bits)
    return FitResult(
        name=f"hash_n/{algo}",
        description="k_n = lo + H(n) mod width  (no free params)",
        params={"algo": algo},
        matched=matched,
        mismatched=mismatched,
        predicted=predicted,
    )


def gen_hash_prev(puzzles: list[Puzzle]) -> FitResult:
    """k_n = lo + H(k_{n-1}) mod width. Chain; uses previous known key."""
    by_n = {p.bits: p for p in puzzles}
    matched, mismatched, predicted = [], [], {}
    for p in puzzles:
        if not p.solved or p.bits < 2:
            continue
        prev = by_n.get(p.bits - 1)
        if prev is None or not prev.solved:
            continue
        cand = _to_range(int.from_bytes(_sha256(prev.private_key), "big"), p)
        predicted[p.bits] = cand
        (matched if cand == p.private_key else mismatched).append(p.bits)
    return FitResult(
        name="hash_prev",
        description="k_n = lo + H(k_{n-1}) mod width  (chained)",
        params={},
        matched=matched,
        mismatched=mismatched,
        predicted=predicted,
    )


def gen_hash_seed_n(
    puzzles: list[Puzzle],
    seeds: list[bytes | int],
    *,
    train_max: int = 70,
) -> list[FitResult]:
    """k_n = lo + H(seed || n) mod width. Search a seed catalog; score on 1..train_max."""
    train = [p for p in puzzles if p.solved and p.bits <= train_max]
    test = [p for p in puzzles if p.solved and p.bits > train_max]
    results: list[FitResult] = []
    for seed in seeds:
        matched_train, mismatched_train = [], []
        matched_test, mismatched_test = [], []
        predicted: dict[int, int] = {}
        for p in train + test:
            if isinstance(seed, bytes):
                d = int.from_bytes(_sha256(seed, p.bits), "big")
            else:
                d = int.from_bytes(_sha256(seed, p.bits), "big")
            cand = _to_range(d, p)
            predicted[p.bits] = cand
            bucket_m, bucket_x = (
                (matched_train, mismatched_train)
                if p.bits <= train_max
                else (matched_test, mismatched_test)
            )
            (bucket_m if cand == p.private_key else bucket_x).append(p.bits)
        label = seed.hex() if isinstance(seed, bytes) else (seed if isinstance(seed, str) else hex(seed))
        results.append(
            FitResult(
                name=f"hash_seed_n/{label}",
                description="k_n = lo + H(seed||n) mod width; fit on 1..70, test on 75..130",
                params={
                    "seed": label,
                    "train_matched": len(matched_train),
                    "train_total": len(train),
                    "test_matched": len(matched_test),
                    "test_total": len(test),
                },
                matched=matched_train + matched_test,
                mismatched=mismatched_train + mismatched_test,
                predicted=predicted,
            )
        )
    # Best-first by train matches, then total matches.
    results.sort(key=lambda r: (r.params["train_matched"], r.n_matched), reverse=True)
    return results


def gen_lcg_per_tier(puzzles: list[Puzzle]) -> FitResult:
    """Per-tier LCG: k_n = (a * n + b) mod width + lo.

    Fit (a, b) from the first two solved keys that share nothing special --
    actually for variable widths an LCG across tiers is ill-defined. Instead we
    ask: is there ONE (a,b) such that for every n, k_n == lo + (a*n+b) mod width?
    With two free params and 70 equations this is overdetermined; we fit on n=20,21
    (mid-size, not tiny-chance) and test everywhere.
    """
    by_n = {p.bits: p for p in puzzles if p.solved}
    if 20 not in by_n or 21 not in by_n:
        return FitResult("lcg_an_plus_b", "insufficient data", {}, [], [])
    # For each n: offset_n = k_n - lo = (a*n + b) mod width_n
    # widths differ, so we use the Chinese-remainder-hostile approach of fitting
    # in integers without mod (offsets equal a*n+b exactly) -- this only works
    # if the creator did NOT wrap, which is unlikely, but worth ruling out.
    o20 = by_n[20].private_key - by_n[20].range_min
    o21 = by_n[21].private_key - by_n[21].range_min
    # o_n = a*n + b  =>  a = o21-o20, b = o20 - 20*a
    a = o21 - o20
    b = o20 - 20 * a
    matched, mismatched, predicted = [], [], {}
    for p in puzzles:
        if not p.solved:
            continue
        # try both the unwrapped form and the mod-width form
        cand_unwrapped = p.range_min + a * p.bits + b
        cand_mod = _to_range(a * p.bits + b, p) if (a * p.bits + b) >= 0 else p.range_min
        cand = cand_mod if p.in_range(cand_mod) else cand_unwrapped
        predicted[p.bits] = cand
        (matched if cand == p.private_key else mismatched).append(p.bits)
    return FitResult(
        name="lcg_an_plus_b",
        description="k_n = lo + (a*n + b) mod width; (a,b) fit on n=20,21",
        params={"a": a, "b": b},
        matched=matched,
        mismatched=mismatched,
        predicted=predicted,
    )


def gen_counter_increment(puzzles: list[Puzzle]) -> FitResult:
    """k_n = k_1 + (n-1)  or  k_n = 2**(n-1) + (k_1 - 1)  (fixed offset into every range)."""
    by_n = {p.bits: p for p in puzzles if p.solved}
    k1 = by_n[1].private_key
    # Form A: same absolute key incremented -- obviously fails for large n.
    # Form B: same *offset into the range*: offset = k_n - lo is constant.
    offsets = {n: by_n[n].private_key - by_n[n].range_min for n in by_n}
    # Is there a single offset that matches many?
    # Check constant-offset hypothesis against n=1's offset (=0).
    matched_const, mismatched_const, predicted = [], [], {}
    target_offset = offsets[1]
    for n, p in by_n.items():
        cand = p.range_min + target_offset
        if cand > p.range_max:
            cand = p.range_min  # wrap
        predicted[n] = cand
        (matched_const if cand == p.private_key else mismatched_const).append(n)
    return FitResult(
        name="constant_range_offset",
        description="k_n = lo + offset0  (same relative position every tier)",
        params={"offset": target_offset},
        matched=matched_const,
        mismatched=mismatched_const,
        predicted=predicted,
    )


def gen_double_plus(puzzles: list[Puzzle]) -> FitResult:
    """k_n = 2*k_{n-1}  or  2*k_{n-1}+1  (bit-shift chain)."""
    by_n = {p.bits: p for p in puzzles}
    matched, mismatched, predicted = [], [], {}
    for p in puzzles:
        if not p.solved or p.bits < 2:
            continue
        prev = by_n.get(p.bits - 1)
        if prev is None or not prev.solved:
            continue
        cands = [2 * prev.private_key, 2 * prev.private_key + 1]
        hit = p.private_key in cands and p.in_range(p.private_key)
        predicted[p.bits] = cands[0]
        (matched if hit else mismatched).append(p.bits)
    return FitResult(
        name="double_prev",
        description="k_n ∈ {2*k_{n-1}, 2*k_{n-1}+1} and in range",
        params={},
        matched=matched,
        mismatched=mismatched,
        predicted=predicted,
    )


# --------------------------------------------------------------------------- #
# Uniform-random null model
# --------------------------------------------------------------------------- #
def null_model_report(puzzles: list[Puzzle]) -> str:
    solved = [p for p in puzzles if p.solved]
    positions = [p.position() for p in solved if p.position() is not None]
    # Autocorr of positions ordered by bits
    solved_sorted = sorted(solved, key=lambda p: p.bits)
    pos = [p.position() for p in solved_sorted]
    lines = [
        "=== Uniform-random null model (what 'created quickly' actually looks like) ===",
        "",
        "If each key is an independent uniform draw in [2**(n-1), 2**n), then:",
        "  * creating all 160 keys takes milliseconds (160 CSPRNG calls),",
        "  * the first 70 solutions give ZERO information about key 71,",
        "  * normalized positions pos=(k-lo)/width are i.i.d. Uniform(0,1).",
        "",
        f"Observed on {len(positions)} known keys:",
        f"  mean(pos)  = {statistics.mean(positions):.4f}   (uniform expects 0.5000)",
        f"  stdev(pos) = {statistics.pstdev(positions):.4f}   (uniform expects 0.2887)",
    ]
    for lag in (1, 2, 3, 5):
        xs, ys = pos[:-lag], pos[lag:]
        if len(xs) < 3:
            continue
        mx, my = statistics.mean(xs), statistics.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        den = (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
        r = num / den if den else 0.0
        lines.append(f"  lag-{lag} autocorrelation of pos = {r:+.4f}   (uniform expects ~0)")
    # Popcount balance
    pcs = [p.private_key.bit_count() / p.bits for p in solved]
    lines.append(
        f"  mean 1-bit fraction = {statistics.mean(pcs):.4f}   (uniform expects 0.5000)"
    )
    lines.append("")
    lines.append(
        "Verdict: the known keys are statistically indistinguishable from independent"
    )
    lines.append(
        "uniform draws. That is exactly what a fast CSPRNG generator produces -- and"
    )
    lines.append(
        "it is also exactly the case in which knowing 1..70 does NOT unlock 71.."
    )
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Pubkey / hash160 information content
# --------------------------------------------------------------------------- #
def info_content_report(puzzles: list[Puzzle]) -> str:
    solved = [p for p in puzzles if p.solved]
    unsolved = [p for p in puzzles if not p.solved]
    unsolved_pub = [p for p in unsolved if p.has_pubkey]
    unsolved_addr = [p for p in unsolved if not p.has_pubkey]

    lines = [
        "=== What public keys vs hash160s actually buy you ===",
        "",
        f"Total puzzles          : {len(puzzles)}",
        f"Solved (privkey known) : {len(solved)}",
        f"Unsolved with pubkey   : {len(unsolved_pub)}  -> {sorted(p.bits for p in unsolved_pub)}",
        f"Unsolved address-only  : {len(unsolved_addr)}  "
        f"(first few: {sorted(p.bits for p in unsolved_addr)[:12]} ...)",
        "",
        "Public key P = x*G  (uncompressed/compressed EC point)",
        "  ENABLES: Pollard's kangaroo / any bounded ECDLP collision search.",
        "  Cost: ~sqrt(W) group operations, W = range width = 2**(n-1).",
        "  This is the 'chain' the collision-demo walks: tame = known-exponent",
        "  herd, wild = P + distance*G herd. Collision recovers x.",
        "  WITHOUT a pubkey there is no wild herd to start -- kangaroo cannot run.",
        "",
        "hash160 = RIPEMD160(SHA256(compressed_pubkey))  (Bitcoin address payload)",
        "  ENABLES: check whether a *candidate* private key is correct",
        "           (derive addr, compare). That is a VERIFY oracle, not a SEARCH.",
        "  Does NOT enable kangaroo, BSGS, or any sqrt(W) ECDLP algorithm,",
        "  because those algorithms need the group element P, not a hash of it.",
        "  Cost of address-only brute force: up to W = 2**(n-1) key->addr derivations.",
        "  For puzzle #71 that is 2**70 ≈ 1e21 checks -- not 'quick' under any chain.",
        "",
        "Solved keys 1..70 as training data",
        "  HELP IF AND ONLY IF there is a shared generative model linking tiers.",
        "  Under the uniform-null model (supported by the stats above), they help",
        "  exactly zero. Under a real shared generator, this oracle script would",
        "  report a Perfect Fit below -- and so far none of the catalog fits.",
        "",
        "C-Theory (already in this repo) is the strongest *structure* found:",
        "  it decomposes every known key exactly as a nested cubic, and gives",
        "  search windows for pubkey-known tiers (#135 etc.). It does NOT",
        "  deterministically spit out the next key from the previous ones.",
        "  See output/ctheory_backtest.md.",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #
DEFAULT_SEEDS: list[bytes | int] = [
    0,
    1,
    2,
    0x1337,
    0xDEADBEEF,
    0xCAFEBABE,
    0xB17C01,  # "bitcoi" nibble-pun
    b"",
    b"bitcoin",
    b"Bitcoin",
    b"puzzle",
    b"Puzzle",
    b"Satoshi",
    b"Nakamoto",
    b"Hal Finney",
    b"Hal",
    b"BTC",
    b"private key",
    b"\x00" * 32,
    b"\xff" * 32,
]


def run_oracle(seed_extra: list[str] | None = None, top_k: int = 8) -> int:
    puzzles = load_puzzles()
    print(__doc__.split("What this is NOT")[0])
    print(null_model_report(puzzles))
    print()
    print(info_content_report(puzzles))
    print()
    print("=== Generator catalog vs known keys (oracle fit) ===")
    print("A Perfect Fit would mean: one parameter set reproduces EVERY known key.")
    print("That is the smoking gun for a recoverable creator method. Looking...\n")

    results: list[FitResult] = []
    results.append(gen_hash_n(puzzles, algo="sha256"))
    results.append(gen_hash_n(puzzles, algo="sha256_le4"))
    results.append(gen_hash_n(puzzles, algo="sha256_be4"))
    results.append(gen_hash_prev(puzzles))
    results.append(gen_lcg_per_tier(puzzles))
    results.append(gen_counter_increment(puzzles))
    results.append(gen_double_plus(puzzles))

    seeds: list[bytes | int] = list(DEFAULT_SEEDS)
    if seed_extra:
        for s in seed_extra:
            seeds.append(s.encode() if not s.startswith("0x") else int(s, 16))
    seed_results = gen_hash_seed_n(puzzles, seeds)
    results.extend(seed_results[:top_k])  # only show top-k seeded variants

    # Rank: perfect first, then by match count.
    results.sort(key=lambda r: (r.perfect, r.n_matched / max(1, r.n_known), r.n_matched), reverse=True)

    any_perfect = False
    for r in results:
        rate = r.n_matched / max(1, r.n_known)
        flag = "PERFECT FIT" if r.perfect else ("partial" if r.n_matched else "no fit")
        if r.perfect:
            any_perfect = True
        print(f"[{flag:11s}] {r.name}")
        print(f"             {r.description}")
        print(f"             matched {r.n_matched}/{r.n_known} known keys  ({rate:.1%})")
        if r.params:
            print(f"             params: {r.params}")
        if r.matched and not r.perfect:
            # Show which n matched -- for seeded hashes these are almost always n<=5 chance hits
            print(f"             matched n = {r.matched}")
        print()

    print("=== Bottom line ===")
    if any_perfect:
        print("A generator in the catalog PERFECTLY reproduced every known key.")
        print("Use its params to predict unsolved tiers and verify against hash160/pubkey.")
        return 0
    print("No generator in the catalog reproduces the known-key chain.")
    print()
    print("Interpretation of 'the creator made this quickly':")
    print("  Fast ≠ shared chain. Drawing 160 independent CSPRNG values in the")
    print("  published ranges takes milliseconds and leaves no recoverable")
    print("  parameters. The stats above match that null model.")
    print()
    print("What WOULD let you 'solve the entire puzzle quickly':")
    print("  1. Discovering a real shared generator (none found here or in the")
    print("     prior C-Theory / TRAILING / Aranyn / synthesis sweeps of this repo), OR")
    print("  2. Having the public key AND running kangaroo at ~sqrt(W) cost")
    print("     (feasible with GPUs for #135; impossible for address-only #71")
    print("     without a pubkey -- hash160 alone is only a verifier).")
    print()
    print("Re-run with extra seeds:  python3 analyze_creator_generator.py --seed 'myseed'")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", action="append", default=[], help="extra seed string or 0xHEX to test (repeatable)")
    ap.add_argument("--top-k", type=int, default=8, help="how many seeded hash variants to print")
    args = ap.parse_args(argv)
    return run_oracle(seed_extra=args.seed, top_k=args.top_k)


if __name__ == "__main__":
    raise SystemExit(main())
