#!/usr/bin/env python3
"""Demo / self-test for Prior-Weighted Stratified Kangaroo (PWSK).

Examples
--------
  python3 demo_pwsk.py                  # concentrated-prior win + uniform tie
  python3 demo_pwsk.py --bits 18 --trials 12
  python3 demo_pwsk.py --solve-bits 16  # recover one synthetic key end-to-end
"""

from __future__ import annotations

import argparse
import json
import random
import sys

from kangaroo_solver.pwsk import (
    benchmark_against_uniform,
    histogram_prior,
    prior_from_solved_puzzles,
    pwsk_solve,
    theoretical_speedup,
    uniform_prior,
)
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul


def cmd_benchmark(args: argparse.Namespace) -> int:
    print("=== PWSK vs classical kangaroo ===\n")
    print("Novel claim: allocate tame budget ∝ π_s·√w_s across strata, share one wild herd.")
    print("Expected: speedup > 1 on concentrated priors; ≈ 1 on flat priors.\n")

    for concentrated in (True, False):
        label = "CONCENTRATED prior (PWSK informed)" if concentrated else "UNIFORM prior (sanity / null)"
        print(f"--- {label} ---")
        result = benchmark_against_uniform(
            bits=args.bits,
            trials=args.trials,
            n_strata=args.strata,
            seed=args.seed,
            concentrated=concentrated,
        )
        print(json.dumps(result, indent=2))
        print()
    return 0


def cmd_solve(args: argparse.Namespace) -> int:
    bits = args.solve_bits
    lo, hi = 1 << (bits - 1), (1 << bits) - 1
    rng = random.Random(args.seed)
    k = rng.randrange(lo, hi + 1)
    pt = scalar_mul(k)
    if pt is None:
        print("bad key")
        return 2
    pub = compress_pubkey(pt)
    prior = prior_from_solved_puzzles(args.strata) if args.empirical else uniform_prior(args.strata)
    print(f"Synthetic {bits}-bit key k={k}")
    print(f"Prior entropy={prior.entropy_bits():.3f} bits  "
          f"theoretical_speedup={theoretical_speedup(prior):.3f}")
    result = pwsk_solve(
        pub, lo, hi, prior=prior, n_strata=args.strata, seed=args.seed,
        total_budget=max(300_000, int(20 * (hi - lo + 1) ** 0.5)),
        tame_per_stratum=8,
    )
    if result is None:
        print("FAILED to recover")
        return 1
    print(f"Recovered k={result.private_key}  match={result.private_key == k}")
    print(f"  stratum={result.stratum_index}  wild_hops={result.wild_hops}  "
          f"tame_DPs={result.tame_hits}")
    return 0 if result.private_key == k else 1


def cmd_prior(args: argparse.Namespace) -> int:
    prior = prior_from_solved_puzzles(args.strata, max_bits=args.max_bits)
    print(f"Empirical prior from solved puzzles (n≤{args.max_bits}), S={args.strata}")
    print(f"  entropy = {prior.entropy_bits():.4f} bits  "
          f"(uniform would be {math_log2(args.strata):.4f})")
    print(f"  theoretical_speedup vs flat = {theoretical_speedup(prior):.4f}")
    print("  masses:")
    for i, m in enumerate(prior.masses):
        bar = "#" * int(m * 60 / max(prior.masses))
        print(f"    [{i:02d}] {m:.4f} {bar}")
    # Compare to a fake peaked prior
    peaked = histogram_prior([0.05] * 40 + [0.5] * 5, args.strata)
    print(f"\nFor contrast, a toy peaked prior speedup = {theoretical_speedup(peaked):.4f}")
    return 0


def math_log2(x: int) -> float:
    import math
    return math.log2(x)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bits", type=int, default=18)
    ap.add_argument("--trials", type=int, default=6)
    ap.add_argument("--strata", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--solve-bits", type=int, default=None, help="Recover one synthetic key at this bit length")
    ap.add_argument("--empirical", action="store_true", help="Use solved-puzzle empirical prior for --solve-bits")
    ap.add_argument("--show-prior", action="store_true", help="Print empirical prior from solved keys")
    ap.add_argument("--max-bits", type=int, default=70)
    args = ap.parse_args(argv)

    if args.show_prior:
        return cmd_prior(args)
    if args.solve_bits is not None:
        return cmd_solve(args)
    return cmd_benchmark(args)


if __name__ == "__main__":
    raise SystemExit(main())
