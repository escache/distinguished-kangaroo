#!/usr/bin/env python3
"""Reproducible bounded-ECDLP collision-search demo on secp256k1 (the Bitcoin curve).

This is an *educational* demonstration of the collision principle behind Pollard's
kangaroo / AMB-KMDS family of bounded discrete-log solvers, hardened so that every
step of the tame and wild walks is:

  * fully deterministic (seeded local RNG + hash-driven jumps, no global RNG state),
  * logged step-by-step (herd, jump size, running distance, point x, DP/collision),
  * fingerprinted (SHA-256 over the ordered step chain) so two runs can be proven
    bit-for-bit identical, and
  * replayable/verifiable from a saved JSON chain.

Honesty note (see feasibility_report): a collision search costs ~sqrt(W) group
operations and, in the all-points variant, ~sqrt(W) memory. That is why this can
recover a key in a 2**16 (or even 2**32-ish, with patience) demo range, but CANNOT
solve the real unsolved Bitcoin puzzles (e.g. #71 = 2**70, #135 = 2**134): their
sqrt(W) work factor (2**35 .. 2**67 EC ops) is far beyond pure Python. Use the
repo's GPU pipeline (kangaroo_solver/, vultr/) for anything near real puzzle sizes.

It deliberately reuses this repo's dependency-free curve arithmetic
(``kangaroo_solver.secp256k1``) instead of the third-party ``ecdsa`` package, so it
runs out of the box in this environment and stays consistent with the real solver.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from dataclasses import asdict, dataclass, field

from kangaroo_solver.secp256k1 import G, N, scalar_mul
from kangaroo_solver.secp256k1 import point_add as _point_add

Point = tuple[int, int] | None  # None == point at infinity (matches repo convention)


# --------------------------------------------------------------------------- #
# Deterministic walk primitives
# --------------------------------------------------------------------------- #
def point_x(pt: Point) -> int | None:
    """x-coordinate of a point, or None for the point at infinity."""
    return None if pt is None else pt[0]


def get_step(pt: Point, mean_step: int) -> int:
    """Deterministic pseudorandom jump size in [1, 2*mean_step].

    Purely a function of the *point* (its x-coordinate), which is what makes the
    walk mix deterministically and lets tame/wild trajectories fuse after they
    land on the same point -- the core kangaroo trick.
    """
    x = point_x(pt)
    if x is None:
        h = 0
    else:
        h = int(hashlib.sha256(x.to_bytes(32, "big")).hexdigest(), 16)
    return (h % (2 * mean_step)) + 1


def is_distinguished(x: int | None, dp_bits: int) -> bool:
    """A point is 'distinguished' when the top ``dp_bits`` bits of x are zero.

    ``dp_bits == 0`` means *every* point is distinguished (store-all variant,
    matching the original demo). Positive values bound tame-table memory, which
    is what a faithful kangaroo does.
    """
    if dp_bits <= 0:
        return True
    if x is None:
        return False
    return (x >> (256 - dp_bits)) == 0


# --------------------------------------------------------------------------- #
# Config / records (everything needed to reproduce the exact chain)
# --------------------------------------------------------------------------- #
@dataclass
class RunConfig:
    """Immutable inputs that pin down the exact chain."""

    bits: int
    width: int
    seed: int
    mean_step: int
    dp_bits: int
    max_steps: int
    tame_start: int
    target_x: int
    target_y: int
    curve: str = "secp256k1"
    order_hex: str = field(default_factory=lambda: format(N, "x"))
    generator_x: int = field(default_factory=lambda: G[0])
    generator_y: int = field(default_factory=lambda: G[1])
    algorithm: str = "bounded-ecdlp-collision (tame+wild, hash jumps)"

    def to_json(self) -> dict:
        return asdict(self)


@dataclass
class StepRecord:
    """One jump of one herd -- the atomic unit of the reproducible chain."""

    it: int
    herd: str  # "tame" | "wild"
    step: int  # jump size s
    distance: int  # running exponent after the jump
    x: int | None  # point x after the jump (None == infinity)
    dp: bool  # landed on a distinguished point?
    collision: bool = False

    def fingerprint_token(self) -> str:
        x = "INF" if self.x is None else format(self.x, "x")
        return f"{self.it}:{self.herd}:{self.step}:{self.distance}:{x}:{int(self.dp)}"


@dataclass
class RunResult:
    config: RunConfig
    recovered: int | None
    iterations: int
    chain_fingerprint: str
    tame_table_size: int
    success: bool
    chain: list[StepRecord] = field(default_factory=list)


def default_seed(bits: int, target_x: int) -> int:
    """Canonical seed derived from the target so a given target always replays.

    Overridable via --seed; recorded in RunConfig either way.
    """
    material = f"{bits}:{target_x}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


# --------------------------------------------------------------------------- #
# Core solver
# --------------------------------------------------------------------------- #
def solve_bounded_ecdlp(
    target: Point,
    width: int,
    *,
    seed: int,
    bits: int,
    dp_bits: int = 0,
    max_steps: int = 1_000_000,
    log_chain: bool = True,
) -> RunResult:
    """Collision search for the exponent x in [0, width) with target = x*G.

    Deterministic given (target, width, seed, dp_bits). Records every step so the
    chain can be fingerprinted and replayed.
    """
    if target is None:
        raise ValueError("target must not be the point at infinity")

    mean_step = int(math.isqrt(width)) + 2
    rng = random.Random(seed)

    # Tame herd starts from a known, in-range, deterministic exponent.
    tame_start = width // 2 + rng.randrange(0, max(1, width // 10))
    tame_pt: Point = scalar_mul(tame_start)
    tame_exp = tame_start

    # Wild herd starts at the (unknown-exponent) target: wild_pt = target + 0*G.
    wild_pt: Point = target
    wild_exp = 0

    config = RunConfig(
        bits=bits,
        width=width,
        seed=seed,
        mean_step=mean_step,
        dp_bits=dp_bits,
        max_steps=max_steps,
        tame_start=tame_start,
        target_x=target[0],
        target_y=target[1],
    )

    seen: dict[int | None, int] = {}  # tame DP x -> absolute tame exponent
    chain: list[StepRecord] = []
    hasher = hashlib.sha256()

    def record(it: int, herd: str, step: int, dist: int, x: int | None, dp: bool, collision: bool = False) -> None:
        rec = StepRecord(it=it, herd=herd, step=step, distance=dist, x=x, dp=dp, collision=collision)
        hasher.update(rec.fingerprint_token().encode())
        if log_chain:
            chain.append(rec)

    recovered: int | None = None
    it = 0
    for it in range(1, max_steps + 1):
        # --- tame jump ---
        s = get_step(tame_pt, mean_step)
        tame_pt = _point_add(tame_pt, scalar_mul(s))
        tame_exp += s
        tx = point_x(tame_pt)
        tdp = is_distinguished(tx, dp_bits)
        record(it, "tame", s, tame_exp, tx, tdp)
        if tdp and tx not in seen:
            seen[tx] = tame_exp

        # --- wild jump ---
        s = get_step(wild_pt, mean_step)
        wild_pt = _point_add(wild_pt, scalar_mul(s))
        wild_exp += s
        wx = point_x(wild_pt)
        wdp = is_distinguished(wx, dp_bits)

        collided = wdp and wx in seen
        candidate = None
        if collided:
            candidate = (seen[wx] - wild_exp) % N
        record(it, "wild", s, wild_exp, wx, wdp, collision=collided)

        if candidate is not None and 0 <= candidate < width and scalar_mul(candidate) == target:
            recovered = candidate
            break

    return RunResult(
        config=config,
        recovered=recovered,
        iterations=it,
        chain_fingerprint=hasher.hexdigest(),
        tame_table_size=len(seen),
        success=recovered is not None,
        chain=chain,
    )


# --------------------------------------------------------------------------- #
# Feasibility (the honest answer to "can we solve the puzzle with this?")
# --------------------------------------------------------------------------- #
_REAL_PUZZLES = {71: 70, 130: 129, 135: 134, 140: 139, 160: 159}
_PY_OPS_PER_SEC = 3.0e4  # generous pure-Python secp256k1 point-adds/sec


def feasibility_report(bits: int) -> str:
    width = 1 << bits
    sqrt_ops = math.sqrt(width)
    lines = [
        "--- Feasibility (collision search costs ~sqrt(W) group ops) ---",
        f"Demo range: W = 2**{bits}  ->  work ~ 2**{bits / 2:.1f} EC ops, "
        f"tame-table memory ~ 2**{bits / 2:.1f} points (store-all variant).",
        f"Pure-Python throughput ~{_PY_OPS_PER_SEC:,.0f} ops/s  ->  "
        f"~{sqrt_ops / _PY_OPS_PER_SEC:.2g} s for this demo range.",
        "Real unsolved Bitcoin puzzles are out of reach for this pure-Python demo:",
    ]
    for num, b in _REAL_PUZZLES.items():
        ops_bits = b / 2
        secs = math.sqrt(1 << b) / _PY_OPS_PER_SEC
        years = secs / (3600 * 24 * 365)
        lines.append(
            f"  puzzle #{num:<3} (2**{b}):  ~2**{ops_bits:.0f} EC ops  "
            f"(~{years:.2g} yr in pure Python; needs the GPU pipeline)."
        )
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Chain persistence + replay
# --------------------------------------------------------------------------- #
def save_chain(result: RunResult, path: str) -> None:
    payload = {
        "config": result.config.to_json(),
        "chain_fingerprint": result.chain_fingerprint,
        "iterations": result.iterations,
        "recovered": result.recovered,
        "success": result.success,
        "tame_table_size": result.tame_table_size,
        "chain": [asdict(r) for r in result.chain],
    }
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)


def replay_chain(path: str) -> bool:
    """Re-run from a saved config and assert an identical chain fingerprint."""
    with open(path) as f:
        payload = json.load(f)
    cfg = payload["config"]
    target = (cfg["target_x"], cfg["target_y"])
    rerun = solve_bounded_ecdlp(
        target,
        cfg["width"],
        seed=cfg["seed"],
        bits=cfg["bits"],
        dp_bits=cfg["dp_bits"],
        max_steps=cfg["max_steps"],
        log_chain=False,
    )
    same_fp = rerun.chain_fingerprint == payload["chain_fingerprint"]
    same_key = rerun.recovered == payload["recovered"]
    print(f"Replay fingerprint match: {same_fp}")
    print(f"  saved : {payload['chain_fingerprint']}")
    print(f"  replay: {rerun.chain_fingerprint}")
    print(f"Replay recovered-key match: {same_key} (key={rerun.recovered})")
    return same_fp and same_key


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bits", type=int, default=16, help="key-range bit length (W = 2**bits). Default 16.")
    ap.add_argument("--seed", type=int, default=None, help="RNG seed; default derives deterministically from the target.")
    ap.add_argument("--dp-bits", type=int, default=0, help="distinguished-point bits (0 = store every tame point).")
    ap.add_argument("--max-steps", type=int, default=1_000_000, help="max iterations before giving up.")
    ap.add_argument("--key", type=lambda s: int(s, 0), default=None, help="fixed hidden key (else random in range).")
    ap.add_argument("--log-chain", metavar="PATH", default=None, help="write full step chain + fingerprint to JSON.")
    ap.add_argument("--replay", metavar="PATH", default=None, help="replay a saved chain JSON and verify fingerprint.")
    ap.add_argument("--max-log-steps", type=int, default=40, help="how many chain steps to print inline.")
    args = ap.parse_args(argv)

    if args.replay:
        ok = replay_chain(args.replay)
        return 0 if ok else 1

    print("=== Reproducible secp256k1 (Bitcoin curve) ECDLP collision-search demo ===\n")
    print(feasibility_report(args.bits))
    print()

    width = 1 << args.bits
    # Deterministic hidden key selection when not supplied.
    key_rng = random.Random(args.seed if args.seed is not None else 0xB17C0)
    x_true = args.key if args.key is not None else key_rng.randrange(1, width)
    if not (0 <= x_true < width):
        print(f"ERROR: key {x_true} outside range [0, 2**{args.bits}).", file=sys.stderr)
        return 2
    target = scalar_mul(x_true)
    seed = args.seed if args.seed is not None else default_seed(args.bits, target[0])

    print(f"Hidden private key x_true = {x_true}")
    print(f"Target P.x starts with     {hex(target[0])[:20]}...")
    print(f"Seed (recorded)            {seed}")
    print(f"DP bits                    {args.dp_bits}\n")

    print("Running deterministic tame+wild collision search...")
    result = solve_bounded_ecdlp(
        target,
        width,
        seed=seed,
        bits=args.bits,
        dp_bits=args.dp_bits,
        max_steps=args.max_steps,
        log_chain=True,
    )

    if result.success:
        print(f"\nSUCCESS after {result.iterations} iterations.")
        print(f"  Recovered key x = {result.recovered}")
        print(f"  Matches x_true  = {result.recovered == x_true}")
        print(f"  Verify x*G == P = {scalar_mul(result.recovered) == target}")
    else:
        print(f"\nNo solution in {result.iterations} iterations (raise --max-steps or --bits down).")

    print(f"  Tame-table size     = {result.tame_table_size}")
    print(f"  Chain fingerprint   = {result.chain_fingerprint}")

    if result.chain:
        print(f"\nFirst {min(args.max_log_steps, len(result.chain))} chain steps "
              f"(it, herd, step, distance, x-prefix, dp, collision):")
        for rec in result.chain[: args.max_log_steps]:
            xp = "INF" if rec.x is None else format(rec.x, "064x")[:12]
            print(f"  {rec.it:>7} {rec.herd:<4} s={rec.step:<6} d={rec.distance:<12} "
                  f"x={xp} dp={int(rec.dp)} col={int(rec.collision)}")

    if args.log_chain:
        save_chain(result, args.log_chain)
        print(f"\nFull chain + config written to {args.log_chain}")
        print(f"Re-verify with: python3 {sys.argv[0]} --replay {args.log_chain}")

    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
