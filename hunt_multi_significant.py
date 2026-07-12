#!/usr/bin/env python3
"""Hunt for a seed with many significant (n>=16) matches against known puzzle keys.

The claim under test
--------------------
"I'm sure there is a seed with 22 or more significant matches."

Under the standard form ``k_n = lo + H(seed||n) mod width`` that probability for
even the *easiest* 22 significant keys is about ``2**-561``. This hunter still
searches aggressively across several generator *families*, tracks the maximum
significant-match count ever seen, and reports every seed that reaches >=2
(the real smoking gun — still expected to be ~0 at practical sweep sizes).

Families
--------
1. sha256 / hmac / double-sha256 with n encodings (be4, ascii, le4, ...)
2. top-n-bits extraction: ``k = (H >> (256-n)) | 2**(n-1)``  (force into range)
3. Python ``random.Random(seed).randrange(lo, hi+1)`` per tier (MT19937)
4. Python ``getrandbits(n-1) + lo``
5. chained ``H(seed || prev_key || n)`` starting from seed as k0

Exit code 0 iff some seed reaches ``--target`` significant matches (default 22).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import random
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "data" / "puzzle_targets.csv"


def load_solved(path: Path = CSV_PATH) -> dict[int, tuple[int, int, int]]:
    """n -> (lo, width, key)."""
    out: dict[int, tuple[int, int, int]] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            pk = row.get("private_key", "").strip()
            if not pk:
                continue
            n = int(row["bits"])
            lo = int(row["range_min"], 16)
            hi = int(row["range_max"], 16)
            out[n] = (lo, hi - lo + 1, int(pk, 16))
    return out


def encode_n(n: int, enc: str) -> bytes:
    if enc == "be4":
        return struct.pack(">I", n)
    if enc == "le4":
        return struct.pack("<I", n)
    if enc == "be8":
        return struct.pack(">Q", n)
    if enc == "ascii":
        return str(n).encode()
    if enc == "int":
        return n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    raise ValueError(enc)


@dataclass
class Hit:
    family: str
    seed_label: str
    significant: list[int]
    total_matched: list[int]

    @property
    def n_sig(self) -> int:
        return len(self.significant)


class BestTracker:
    def __init__(self) -> None:
        self.best_sig = 0
        self.best: Hit | None = None
        self.multi: list[Hit] = []  # n_sig >= 2
        self.checked = 0
        self.t0 = time.time()

    def observe(self, hit: Hit) -> None:
        self.checked += 1
        if hit.n_sig > self.best_sig:
            self.best_sig = hit.n_sig
            self.best = hit
            print(
                f"  NEW BEST significant={hit.n_sig}  family={hit.family}  "
                f"seed={hit.seed_label}  matched_n={hit.significant}",
                flush=True,
            )
        if hit.n_sig >= 2:
            self.multi.append(hit)
            print(
                f"  *** MULTI significant={hit.n_sig}  family={hit.family}  "
                f"seed={hit.seed_label}  n={hit.significant}",
                flush=True,
            )

    def progress(self, every: int = 200_000) -> None:
        if self.checked and self.checked % every == 0:
            dt = time.time() - self.t0
            rate = self.checked / max(dt, 1e-9)
            print(
                f"  ... checked={self.checked:,}  ({rate:,.0f}/s)  "
                f"best_sig={self.best_sig}  multi_seeds={len(self.multi)}",
                flush=True,
            )


def score_hash_mod(
    solved: dict[int, tuple[int, int, int]],
    seed_b: bytes,
    *,
    enc: str,
    mode: str,
    sig_n: int,
) -> Hit:
    matched: list[int] = []
    significant: list[int] = []
    for n, (lo, width, key) in solved.items():
        nb = encode_n(n, enc)
        if mode == "sha256":
            d = int.from_bytes(hashlib.sha256(seed_b + nb).digest(), "big")
        elif mode == "hmac":
            d = int.from_bytes(hmac.new(seed_b, nb, hashlib.sha256).digest(), "big")
        elif mode == "dsha":
            d = int.from_bytes(
                hashlib.sha256(hashlib.sha256(seed_b + nb).digest()).digest(), "big"
            )
        else:
            raise ValueError(mode)
        if lo + (d % width) == key:
            matched.append(n)
            if n >= sig_n:
                significant.append(n)
    return Hit(f"{mode}/{enc}/mod", seed_b.hex() or "00", significant, matched)


def score_hash_topbits(
    solved: dict[int, tuple[int, int, int]],
    seed_b: bytes,
    *,
    enc: str,
    sig_n: int,
) -> Hit:
    """k = top n bits of SHA256(seed||n), forced into [2**(n-1), 2**n)."""
    matched: list[int] = []
    significant: list[int] = []
    for n, (lo, width, key) in solved.items():
        d = int.from_bytes(hashlib.sha256(seed_b + encode_n(n, enc)).digest(), "big")
        top = d >> (256 - n)
        cand = top | (1 << (n - 1))  # force high bit
        cand &= (1 << n) - 1
        if cand == key:
            matched.append(n)
            if n >= sig_n:
                significant.append(n)
    return Hit(f"sha256/{enc}/topbits", seed_b.hex() or "00", significant, matched)


def score_py_randrange(
    solved: dict[int, tuple[int, int, int]],
    seed: int,
    *,
    sig_n: int,
    ordered_ns: list[int],
) -> Hit:
    rng = random.Random(seed)
    matched: list[int] = []
    significant: list[int] = []
    for n in ordered_ns:
        lo, width, key = solved[n]
        cand = rng.randrange(lo, lo + width)
        if cand == key:
            matched.append(n)
            if n >= sig_n:
                significant.append(n)
    return Hit("python/randrange", hex(seed), significant, matched)


def score_py_getrandbits(
    solved: dict[int, tuple[int, int, int]],
    seed: int,
    *,
    sig_n: int,
    ordered_ns: list[int],
) -> Hit:
    rng = random.Random(seed)
    matched: list[int] = []
    significant: list[int] = []
    for n in ordered_ns:
        lo, width, key = solved[n]
        cand = lo + rng.getrandbits(n - 1)
        if cand == key:
            matched.append(n)
            if n >= sig_n:
                significant.append(n)
    return Hit("python/getrandbits", hex(seed), significant, matched)


def score_chained(
    solved: dict[int, tuple[int, int, int]],
    seed_b: bytes,
    *,
    sig_n: int,
    ordered_ns: list[int],
) -> Hit:
    """k_n = lo + H(seed || k_{prev} || n) mod width, walking tiers in order."""
    matched: list[int] = []
    significant: list[int] = []
    prev = int.from_bytes(hashlib.sha256(seed_b).digest(), "big")
    for n in ordered_ns:
        lo, width, key = solved[n]
        material = seed_b + prev.to_bytes(32, "big") + encode_n(n, "be4")
        d = int.from_bytes(hashlib.sha256(material).digest(), "big")
        cand = lo + (d % width)
        # advance chain with the TRUE key when scoring (creator would use generated)
        # For detection we must use generated cand as next prev — else we leak oracle.
        prev = cand
        if cand == key:
            matched.append(n)
            if n >= sig_n:
                significant.append(n)
    return Hit("chained/sha256", seed_b.hex() or "00", significant, matched)


def chance_report(solved: dict[int, tuple[int, int, int]], sig_n: int, trials: int) -> None:
    sig_keys = [n for n in solved if n >= sig_n]
    exp_per = sum(2 ** (1 - n) for n in sig_keys)
    easiest = sorted(sig_keys)[:22]
    log2_p22 = sum(1 - n for n in easiest)
    print("=== Chance model (uniform independent keys) ===")
    print(f"  significant known keys (n>={sig_n}): {len(sig_keys)}")
    print(f"  E[sig matches] per random seed     : {exp_per:.6e}")
    print(f"  E[sig matches] over {trials:,} trials : {exp_per * trials:.2f}")
    print(f"  E[multi (≥2) seeds] over trials    : ~{(exp_per**2 / 2) * trials:.3e}")
    print(f"  easiest-22 keys                    : {easiest}")
    print(f"  log2 P(one seed hits those 22)     : {log2_p22}")
    print(f"  => ~2^{-log2_p22} trials needed for that event by chance")
    print()


def run_hunt(
    *,
    limit: int,
    target: int,
    sig_n: int,
    families: list[str],
) -> int:
    solved = load_solved()
    ordered_ns = sorted(solved)
    tracker = BestTracker()

    print(__doc__.split("Families")[0])
    chance_report(solved, sig_n, limit)
    print(f"Hunting families={families}  seeds=0..{limit - 1:,}  target_sig>={target}\n")

    for seed in range(limit):
        seed_b4 = seed.to_bytes(4, "big")
        seed_min = seed.to_bytes(max(1, (seed.bit_length() + 7) // 8), "big") if seed else b"\x00"

        if "sha_mod" in families:
            for enc in ("be4", "ascii"):
                for mode in ("sha256",):
                    tracker.observe(
                        score_hash_mod(solved, seed_b4 if enc == "be4" else seed_min,
                                       enc=enc, mode=mode, sig_n=sig_n)
                    )
        if "sha_top" in families:
            for enc in ("be4", "ascii"):
                tracker.observe(
                    score_hash_topbits(solved, seed_b4 if enc == "be4" else seed_min,
                                       enc=enc, sig_n=sig_n)
                )
        if "py_rr" in families:
            tracker.observe(score_py_randrange(solved, seed, sig_n=sig_n, ordered_ns=ordered_ns))
        if "py_gr" in families:
            tracker.observe(score_py_getrandbits(solved, seed, sig_n=sig_n, ordered_ns=ordered_ns))
        if "chain" in families:
            tracker.observe(score_chained(solved, seed_b4, sig_n=sig_n, ordered_ns=ordered_ns))

        tracker.progress()

        if tracker.best_sig >= target:
            print(f"\nTARGET REACHED: significant={tracker.best_sig} >= {target}")
            print(f"  {tracker.best}")
            return 0

    dt = time.time() - tracker.t0
    print()
    print("=== Hunt result ===")
    print(f"  trials observed     : {tracker.checked:,}  in {dt:.1f}s")
    print(f"  best significant    : {tracker.best_sig}")
    if tracker.best:
        print(f"  best seed           : family={tracker.best.family} seed={tracker.best.seed_label}")
        print(f"  best matched n      : {tracker.best.significant or tracker.best.total_matched}")
    print(f"  multi-sig seeds (≥2): {len(tracker.multi)}")
    if tracker.multi:
        for h in tracker.multi[:20]:
            print(f"    {h.family} {h.seed_label} -> {h.significant}")
    print()
    if tracker.best_sig >= target:
        print(f"Claim SUPPORTED: found seed with {tracker.best_sig} >= {target} significant matches.")
        return 0
    print(f"Claim NOT supported in this hunt: best_sig={tracker.best_sig} < target={target}.")
    print("Under the uniform null, ≥22 significant matches is ~2^-561 — not findable by sweep.")
    print("A real shared generator would have shown multi-sig (≥2) hits long before 22.")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=2_000_000, help="integer seeds 0..limit-1")
    ap.add_argument("--target", type=int, default=22, help="significant-match count that wins")
    ap.add_argument("--sig-n", type=int, default=16, help="n threshold for 'significant'")
    ap.add_argument(
        "--families",
        default="sha_mod,sha_top,py_rr,py_gr,chain",
        help="comma list: sha_mod,sha_top,py_rr,py_gr,chain",
    )
    args = ap.parse_args(argv)
    families = [x.strip() for x in args.families.split(",") if x.strip()]
    return run_hunt(limit=args.limit, target=args.target, sig_n=args.sig_n, families=families)


if __name__ == "__main__":
    raise SystemExit(main())
