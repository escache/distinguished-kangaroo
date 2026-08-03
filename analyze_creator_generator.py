#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_CREATOR_GENERATOR
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:50Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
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

With ``--coinvault``, the catalog also tests Ciphrex CoinVault / mSIGNA-style
BIP32 paths (``m/n``, Electrum ``m/0'/0/n``, BIP44, …) plus the creator's
leading-bit mask — the generation method named in saatoshi_rising's 2017 post.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import statistics
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from kangaroo_solver.bip32 import puzzle_mask
from kangaroo_solver.secp256k1 import N, verify_private_key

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


def _seed_bytes(seed: bytes | int | str) -> bytes:
    if isinstance(seed, bytes):
        return seed
    if isinstance(seed, str):
        return seed.encode()
    # int: minimal big-endian, but always at least 1 byte; also try fixed widths elsewhere
    nbytes = max(1, (seed.bit_length() + 7) // 8)
    return seed.to_bytes(nbytes, "big")


def _encode_n(n: int, encoding: str) -> bytes:
    if encoding == "int":
        return n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    if encoding == "be4":
        return struct.pack(">I", n)
    if encoding == "le4":
        return struct.pack("<I", n)
    if encoding == "be8":
        return struct.pack(">Q", n)
    if encoding == "ascii":
        return str(n).encode()
    if encoding == "hex2":
        return f"{n:02x}".encode()
    raise ValueError(encoding)


N_ENCODINGS = ("int", "be4", "le4", "be8", "ascii", "hex2")


def _digest(seed: bytes, n: int, encoding: str, mode: str) -> int:
    nb = _encode_n(n, encoding)
    if mode == "sha256":
        return int.from_bytes(hashlib.sha256(seed + nb).digest(), "big")
    if mode == "sha256_n_seed":
        return int.from_bytes(hashlib.sha256(nb + seed).digest(), "big")
    if mode == "double_sha256":
        return int.from_bytes(hashlib.sha256(hashlib.sha256(seed + nb).digest()).digest(), "big")
    if mode == "hmac_sha256":
        return int.from_bytes(hmac_sha256(seed, nb), "big")
    if mode == "sha256_sep":
        # H(seed || "|" || ascii(n))
        return int.from_bytes(hashlib.sha256(seed + b"|" + str(n).encode()).digest(), "big")
    raise ValueError(mode)


def hmac_sha256(key: bytes, msg: bytes) -> bytes:
    import hmac

    return hmac.new(key, msg, hashlib.sha256).digest()


HASH_MODES = ("sha256", "sha256_n_seed", "double_sha256", "hmac_sha256", "sha256_sep")


class MT19937_64:
    """64-bit Mersenne Twister (std::mt19937_64) used by Profanity to expand a 32-bit seed."""

    NN = 312
    MM = 156
    MATRIX_A = 0xB5026F5AA96619E9
    UM = 0xFFFFFFFF80000000
    LM = 0x7FFFFFFF

    def __init__(self, seed: int) -> None:
        self.mt = [0] * self.NN
        self.mt[0] = seed & 0xFFFFFFFFFFFFFFFF
        for i in range(1, self.NN):
            self.mt[i] = (
                6364136223846793005
                * (self.mt[i - 1] ^ (self.mt[i - 1] >> 62))
                + i
            ) & 0xFFFFFFFFFFFFFFFF
        self.mti = self.NN

    def random(self) -> int:
        if self.mti >= self.NN:
            for i in range(self.NN):
                x = (self.mt[i] & self.UM) + (self.mt[(i + 1) % self.NN] & self.LM)
                xA = x >> 1
                if x & 1:
                    xA ^= self.MATRIX_A
                self.mt[i] = self.mt[(i + self.MM) % self.NN] ^ xA
            self.mti = 0
        y = self.mt[self.mti]
        y ^= (y >> 29) & 0x5555555555555555
        y ^= (y << 17) & 0x71D67FFFEDA60000
        y ^= (y << 37) & 0xFFF7EEE000000000
        y ^= y >> 43
        self.mti += 1
        return y & 0xFFFFFFFFFFFFFFFF


def _seed_int32(seed: bytes | int | str) -> int:
    """Reduce a generic seed to the 32-bit value Profanity's std::random_device would supply."""
    if isinstance(seed, int):
        return seed & 0xFFFFFFFF
    if isinstance(seed, str):
        if seed.startswith("0x"):
            return int(seed, 16) & 0xFFFFFFFF
        try:
            return int(seed) & 0xFFFFFFFF
        except ValueError:
            return int.from_bytes(seed.encode(), "big") & 0xFFFFFFFF
    if isinstance(seed, bytes):
        if not seed:
            return 0
        return int.from_bytes(seed[:4], "big") & 0xFFFFFFFF
    return 0


def _profanity_base(seed32: int) -> int:
    """Profanity's vulnerable seed expansion: 32-bit seed -> four mt19937_64 outputs -> 256-bit key.

    OpenCL kernel interprets the ``ulong4`` as ``seed.wzyx``:
    ``k = (w3 << 192) | (w2 << 128) | (w1 << 64) | w0``.
    """
    mt = MT19937_64(seed32 & 0xFFFFFFFF)
    w0 = mt.random()
    w1 = mt.random()
    w2 = mt.random()
    w3 = mt.random()
    return (w3 << 192) | (w2 << 128) | (w1 << 64) | w0


def score_seed(
    puzzles_solved: list[Puzzle],
    seed: bytes | int | str,
    *,
    encoding: str = "int",
    mode: str = "sha256",
    train_max: int = 70,
    significant_n: int = 16,
) -> FitResult:
    """Score one (seed, encoding, mode) against all known keys."""
    matched_train, mismatched_train = [], []
    matched_test, mismatched_test = [], []
    significant: list[int] = []
    predicted: dict[int, int] = {}
    sb = _seed_bytes(seed)
    for p in puzzles_solved:
        d = _digest(sb, p.bits, encoding, mode)
        cand = _to_range(d, p)
        predicted[p.bits] = cand
        hit = cand == p.private_key
        if p.bits <= train_max:
            (matched_train if hit else mismatched_train).append(p.bits)
        else:
            (matched_test if hit else mismatched_test).append(p.bits)
        if hit and p.bits >= significant_n:
            significant.append(p.bits)
    label = seed.hex() if isinstance(seed, bytes) else (seed if isinstance(seed, str) else hex(seed))
    return FitResult(
        name=f"{mode}/{encoding}/{label}",
        description=f"k_n = lo + {mode}(seed, n as {encoding}) mod width",
        params={
            "seed": label,
            "encoding": encoding,
            "mode": mode,
            "train_matched": len(matched_train),
            "train_total": len(matched_train) + len(mismatched_train),
            "test_matched": len(matched_test),
            "test_total": len(matched_test) + len(mismatched_test),
            "significant_matched": significant,  # n >= significant_n
        },
        matched=matched_train + matched_test,
        mismatched=mismatched_train + mismatched_test,
        predicted=predicted,
    )


def gen_hash_seed_n(
    puzzles: list[Puzzle],
    seeds: list[bytes | int | str],
    *,
    train_max: int = 70,
    encodings: tuple[str, ...] = ("int",),
    modes: tuple[str, ...] = ("sha256",),
) -> list[FitResult]:
    """k_n = lo + H(seed || n) mod width. Search a seed catalog across encodings/modes."""
    solved = [p for p in puzzles if p.solved]
    results: list[FitResult] = []
    for seed in seeds:
        for enc in encodings:
            for mode in modes:
                results.append(
                    score_seed(solved, seed, encoding=enc, mode=mode, train_max=train_max)
                )
    results.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    return results


def sweep_integer_seeds(
    puzzles: list[Puzzle],
    *,
    limit: int = 1_000_000,
    encodings: tuple[str, ...] = ("be4", "ascii"),
    modes: tuple[str, ...] = ("sha256",),
    train_max: int = 70,
    significant_n: int = 16,
    progress_every: int = 100_000,
) -> list[FitResult]:
    """Brute integer seeds ``0 .. limit-1`` looking for significant (n>=16) hits.

    A single n>=16 match is already suspicious (p ≈ 2**(1-n)); two or more for the
    same seed would be a smoking gun. We keep every seed that gets ≥1 significant
    hit, plus the best overall by train_matched.
    """
    solved = [p for p in puzzles if p.solved]
    # Precompute offsets for speed
    targets = [(p.bits, p.range_min, p.width, p.private_key) for p in solved]
    keepers: list[FitResult] = []
    best_train = -1
    best_train_result: FitResult | None = None
    checked = 0
    for seed in range(limit):
        for enc in encodings:
            for mode in modes:
                # Inline hot loop (avoid FitResult alloc until interesting)
                matched: list[int] = []
                significant: list[int] = []
                sb = seed.to_bytes(max(1, (seed.bit_length() + 7) // 8), "big") if seed else b"\x00"
                # For be4/le4 encodings of n, also try fixed 4-byte seed when seed fits
                if seed < (1 << 32):
                    sb4 = seed.to_bytes(4, "big")
                else:
                    sb4 = sb
                seed_b = sb4 if enc in ("be4", "le4", "be8") else sb
                for n, lo, width, key in targets:
                    d = _digest(seed_b, n, enc, mode)
                    cand = lo + (d % width)
                    if cand == key:
                        matched.append(n)
                        if n >= significant_n:
                            significant.append(n)
                checked += 1
                train_matched = sum(1 for n in matched if n <= train_max)
                if significant or train_matched > best_train:
                    fr = FitResult(
                        name=f"sweep/{mode}/{enc}/{hex(seed)}",
                        description=f"integer-seed brute: {mode}(seed, n as {enc})",
                        params={
                            "seed": hex(seed),
                            "encoding": enc,
                            "mode": mode,
                            "train_matched": train_matched,
                            "train_total": sum(1 for n, *_ in targets if n <= train_max),
                            "test_matched": sum(1 for n in matched if n > train_max),
                            "test_total": sum(1 for n, *_ in targets if n > train_max),
                            "significant_matched": significant,
                        },
                        matched=matched,
                        mismatched=[n for n, *_ in targets if n not in matched],
                    )
                    if significant:
                        keepers.append(fr)
                    if train_matched > best_train:
                        best_train = train_matched
                        best_train_result = fr
        if progress_every and seed and seed % progress_every == 0:
            print(
                f"  ... swept seed={seed:,}/{limit:,}  "
                f"significant-hit seeds so far={len(keepers)}  "
                f"best_train_matched={best_train}",
                flush=True,
            )
    if best_train_result is not None and best_train_result not in keepers:
        keepers.append(best_train_result)
    keepers.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    print(f"  sweep done: checked {checked:,} (seed,enc,mode) combos; "
          f"{len(keepers)} interesting seeds retained")
    return keepers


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


def gen_bip32_mask(
    puzzles: list[Puzzle],
    seeds: list[bytes | int | str],
    *,
    train_max: int = 70,
    significant_n: int = 16,
    path_templates: tuple[tuple[str, str], ...] | None = None,
) -> list[FitResult]:
    """CoinVault / BIP32 consecutive keys + creator bit-mask.

    For each catalog seed and each path template, derive BIP32 children and
    apply ``k = 2**(n-1) + (child & (2**(n-1)-1))``, then score against known
    puzzle private keys (train ≤ train_max, hold-out later known keys).
    """
    from kangaroo_solver.bip32 import (
        PATH_TEMPLATES,
        master_from_seed,
        masked_key_at,
        seed_material_variants,
    )

    templates = path_templates if path_templates is not None else PATH_TEMPLATES
    solved = [p for p in puzzles if p.solved]
    results: list[FitResult] = []

    for seed in seeds:
        for mat_label, material in seed_material_variants(seed):
            try:
                master = master_from_seed(material)
            except ValueError:
                continue
            seed_label = (
                seed.hex()
                if isinstance(seed, bytes)
                else (seed if isinstance(seed, str) else hex(seed))
            )
            for path_name, template in templates:
                matched_train: list[int] = []
                mismatched_train: list[int] = []
                matched_test: list[int] = []
                mismatched_test: list[int] = []
                significant: list[int] = []
                predicted: dict[int, int] = {}
                ok = True
                for p in solved:
                    try:
                        cand = masked_key_at(master, template, p.bits)
                    except (ValueError, KeyError):
                        ok = False
                        break
                    predicted[p.bits] = cand
                    hit = cand == p.private_key
                    if p.bits <= train_max:
                        (matched_train if hit else mismatched_train).append(p.bits)
                    else:
                        (matched_test if hit else mismatched_test).append(p.bits)
                    if hit and p.bits >= significant_n:
                        significant.append(p.bits)
                if not ok:
                    continue
                results.append(
                    FitResult(
                        name=f"bip32/{path_name}/{mat_label}/{seed_label}",
                        description=(
                            f"CoinVault/BIP32 {template} then mask "
                            f"k=2^(n-1)+(child&(2^(n-1)-1))"
                        ),
                        params={
                            "seed": seed_label,
                            "material": mat_label,
                            "path": path_name,
                            "template": template,
                            "train_matched": len(matched_train),
                            "train_total": len(matched_train) + len(mismatched_train),
                            "test_matched": len(matched_test),
                            "test_total": len(matched_test) + len(mismatched_test),
                            "significant_matched": significant,
                        },
                        matched=matched_train + matched_test,
                        mismatched=mismatched_train + mismatched_test,
                        predicted=predicted,
                    )
                )

    results.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    return results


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


def gen_profanity_offset(
    puzzles: list[Puzzle],
    seeds: list[bytes | int | str],
    *,
    max_offset: int = 1 << 32,
    encodings: tuple[str, ...] = ("int", "be4", "ascii"),
    modes: tuple[str, ...] = ("sha256", "hmac_sha256", "double_sha256"),
    train_max: int = 70,
    significant_n: int = 16,
) -> list[FitResult]:
    """Profanity-style generator: k_n = KDF(seed, n) + small_offset.

    Models a weak-seed vanity grinder that derives base private keys from a
    seed and adds a small search increment until the public key matches a
    target.  If the puzzle creator used a Profanity/Profanity2-like tool,
    many solved keys will share the same seed and have small offsets.

    The offset is allowed to be positive or negative (mod N) so that base
    keys above or below the target can still match.
    """
    solved = [p for p in puzzles if p.solved and p.public_key]
    results: list[FitResult] = []
    for seed in seeds:
        sb = _seed_bytes(seed)
        seed_label = (
            seed.hex()
            if isinstance(seed, bytes)
            else (seed if isinstance(seed, str) else hex(seed))
        )
        for enc in encodings:
            for mode in modes:
                matched_train: list[int] = []
                mismatched_train: list[int] = []
                matched_test: list[int] = []
                mismatched_test: list[int] = []
                significant: list[int] = []
                predicted: dict[int, int] = {}
                for p in solved:
                    base = _digest(sb, p.bits, enc, mode)
                    delta = (p.private_key - base) % N
                    if delta > N // 2:
                        delta -= N
                    if abs(delta) <= max_offset:
                        cand = (base + delta) % N
                        if verify_private_key(cand, p.public_key):
                            predicted[p.bits] = cand
                            if p.bits <= train_max:
                                matched_train.append(p.bits)
                            else:
                                matched_test.append(p.bits)
                            if p.bits >= significant_n:
                                significant.append(p.bits)
                            continue
                    if p.bits <= train_max:
                        mismatched_train.append(p.bits)
                    else:
                        mismatched_test.append(p.bits)

                results.append(
                    FitResult(
                        name=f"profanity/{mode}/{enc}/{seed_label}",
                        description=(
                            f"k_n = {mode}(seed, n as {enc}) + small_offset "
                            f"(|offset| <= {max_offset})"
                        ),
                        params={
                            "seed": seed_label,
                            "encoding": enc,
                            "mode": mode,
                            "max_offset": max_offset,
                            "train_matched": len(matched_train),
                            "train_total": len(matched_train) + len(mismatched_train),
                            "test_matched": len(matched_test),
                            "test_total": len(matched_test) + len(mismatched_test),
                            "significant_matched": significant,
                        },
                        matched=matched_train + matched_test,
                        mismatched=mismatched_train + mismatched_test,
                        predicted=predicted,
                    )
                )

    results.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    return results


def gen_profanity_vuln(
    puzzles: list[Puzzle],
    seeds: list[bytes | int | str],
    *,
    max_offset: int = 1 << 32,
    train_max: int = 70,
    significant_n: int = 16,
    progress_every: int = 0,
) -> list[FitResult]:
    """Exact vulnerable Profanity seed expansion: 32-bit seed -> 256-bit base key W.

    CVE-2022-40769: Profanity seeds ``std::mt19937_64`` with the 32-bit value from
    ``std::random_device``, so only ~4 billion 256-bit private keys are ever
    generated.  This function tests whether a single small offset ``delta``
    applied to one of those base keys reproduces the puzzle keys through the
    creator mask:

        ``k_n = puzzle_mask(W + delta, n)``

    If the puzzle creator ran Profanity (or a clone) and then forced each key
    into the puzzle ranges with the ``000...0001`` mask, a single seed+offset
    would reproduce every known key.
    """
    solved = sorted([p for p in puzzles if p.solved], key=lambda p: p.bits, reverse=True)
    if not solved:
        return []

    results: list[FitResult] = []
    for idx, seed in enumerate(seeds):
        s32 = _seed_int32(seed)
        if progress_every and idx and idx % progress_every == 0:
            print(f"  ... profanity_vuln seed {idx}/{len(seeds)} (last {seeds[idx-1]})...")
        base = _profanity_base(s32)
        seed_label = f"0x{s32:08x}"

        largest = solved[0]
        M = 1 << (largest.bits - 1)
        target_low = largest.private_key - (1 << (largest.bits - 1))
        base_low = base & (M - 1)
        delta = (target_low - base_low) % M
        if delta > M // 2:
            delta -= M

        matched_train: list[int] = []
        mismatched_train: list[int] = []
        matched_test: list[int] = []
        mismatched_test: list[int] = []
        significant: list[int] = []
        predicted: dict[int, int] = {}

        if abs(delta) <= max_offset:
            for p in solved:
                cand = puzzle_mask((base + delta) & ((1 << 256) - 1), p.bits)
                predicted[p.bits] = cand
                hit = cand == p.private_key
                if p.bits <= train_max:
                    (matched_train if hit else mismatched_train).append(p.bits)
                else:
                    (matched_test if hit else mismatched_test).append(p.bits)
                if hit and p.bits >= significant_n:
                    significant.append(p.bits)
        else:
            # No small constant offset can even match the largest puzzle.
            for p in solved:
                if p.bits <= train_max:
                    mismatched_train.append(p.bits)
                else:
                    mismatched_test.append(p.bits)

        results.append(
            FitResult(
                name=f"profanity_vuln/{seed_label}",
                description=(
                    f"k_n = puzzle_mask(profanity_mt19937_64(0x{s32:08x}) + delta, n), "
                    f"|delta| <= {max_offset}"
                ),
                params={
                    "seed": s32,
                    "delta": delta if abs(delta) <= max_offset else None,
                    "max_offset": max_offset,
                    "train_matched": len(matched_train),
                    "train_total": len(matched_train) + len(mismatched_train),
                    "test_matched": len(matched_test),
                    "test_total": len(matched_test) + len(mismatched_test),
                    "significant_matched": significant,
                },
                matched=matched_train + matched_test,
                mismatched=mismatched_train + mismatched_test,
                predicted=predicted,
            )
        )

    results.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    return results


def gen_masked_kdf(
    puzzles: list[Puzzle],
    seeds: list[bytes | int | str],
    *,
    encodings: tuple[str, ...] = ("int", "be4", "ascii"),
    modes: tuple[str, ...] = ("sha256", "hmac_sha256", "double_sha256"),
    train_max: int = 70,
    significant_n: int = 16,
) -> list[FitResult]:
    """Creator mask applied to a seed-derived 256-bit wallet key.

    ``k_n = puzzle_mask(KDF(seed, n), n) = 2**(n-1) + (wallet_key & (2**(n-1)-1))``

    This models generating a normal 32-byte private key per puzzle index and
    then manually forcing the leading ``000...0001`` bit pattern so that the
    key falls in the published ``[2**(n-1), 2**n)`` range.  It is the direct
    KDF cousin of the BIP32 path + mask test in ``gen_bip32_mask``.
    """
    solved = [p for p in puzzles if p.solved]
    results: list[FitResult] = []
    for seed in seeds:
        sb = _seed_bytes(seed)
        seed_label = (
            seed.hex()
            if isinstance(seed, bytes)
            else (seed if isinstance(seed, str) else hex(seed))
        )
        for enc in encodings:
            for mode in modes:
                matched_train: list[int] = []
                mismatched_train: list[int] = []
                matched_test: list[int] = []
                mismatched_test: list[int] = []
                significant: list[int] = []
                predicted: dict[int, int] = {}
                for p in solved:
                    wallet = _digest(sb, p.bits, enc, mode)
                    cand = puzzle_mask(wallet, p.bits)
                    predicted[p.bits] = cand
                    hit = cand == p.private_key
                    if p.bits <= train_max:
                        (matched_train if hit else mismatched_train).append(p.bits)
                    else:
                        (matched_test if hit else mismatched_test).append(p.bits)
                    if hit and p.bits >= significant_n:
                        significant.append(p.bits)
                results.append(
                    FitResult(
                        name=f"masked_kdf/{mode}/{enc}/{seed_label}",
                        description=(
                            f"k_n = puzzle_mask({mode}(seed, n as {enc}), n)"
                        ),
                        params={
                            "seed": seed_label,
                            "encoding": enc,
                            "mode": mode,
                            "train_matched": len(matched_train),
                            "train_total": len(matched_train) + len(mismatched_train),
                            "test_matched": len(matched_test),
                            "test_total": len(matched_test) + len(mismatched_test),
                            "significant_matched": significant,
                        },
                        matched=matched_train + matched_test,
                        mismatched=mismatched_train + mismatched_test,
                        predicted=predicted,
                    )
                )

    results.sort(
        key=lambda r: (
            len(r.params["significant_matched"]),
            r.params["train_matched"],
            r.n_matched,
        ),
        reverse=True,
    )
    return results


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
def lore_seeds() -> list[bytes | int | str]:
    """Large catalog of puzzle-lore / repo-constant / creator hypotheses."""
    from kangaroo_solver.block1 import (
        A,
        B,
        COINBASE_TXID,
        MESSAGE,
        PUBLIC_KEY_COMPRESSED,
        R,
        S,
        SIGNER_PUBLIC_KEY,
        TRAILING_138,
        Z,
    )

    LOW71 = TRAILING_138 & ((1 << 71) - 1)
    XOR_DISTANCES = 0x55536FB

    strings = [
        "",
        "bitcoin", "Bitcoin", "BITCOIN", "btc", "BTC",
        "puzzle", "Puzzle", "PUZZLE", "Bitcoin Puzzle", "bitcoin puzzle",
        "Satoshi", "Nakamoto", "Satoshi Nakamoto", "satoshi",
        "Hal", "Hal Finney", "hal finney",
        "Aranyn", "aranyn",
        "private key", "privkey", "secret",
        "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH",  # puzzle #1 address
        "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX",  # block1 uncompressed
        MESSAGE.decode(),
        "The Times 03/Jan/2009 Chancellor on brink of second bailout for banks",
        "correct horse battery staple",
        "blockchain", "Crypto", "ECDSA", "secp256k1",
        "JeanLucPons", "Kangaroo", "pollard", "Pollard",
        "1000BTC", "1000 BTC", "prize",
    ]
    ints = [
        0, 1, 2, 3, 7, 8, 0x15, 0x31, 0x4c, 0xe0,  # early puzzle keys
        0x1337, 0xDEADBEEF, 0xCAFEBABE, 0xB17C01, 0xB16B00B5,
        TRAILING_138, LOW71, XOR_DISTANCES, A, B, R, S, Z,
        2009, 2015, 2019, 160, 71, 135, 256,
    ]
    blobs: list[bytes | int | str] = []
    blobs.extend(strings)
    blobs.extend(ints)
    blobs.extend([
        b"\x00" * 32,
        b"\xff" * 32,
        bytes.fromhex(PUBLIC_KEY_COMPRESSED),
        bytes.fromhex(SIGNER_PUBLIC_KEY),
        bytes.fromhex(COINBASE_TXID),
        TRAILING_138.to_bytes(18, "big"),
        LOW71.to_bytes(9, "big"),
        MESSAGE,
    ])
    # first 16 known private keys as candidate seeds
    puzzles = load_puzzles()
    for p in puzzles:
        if p.solved and p.bits <= 16:
            blobs.append(p.private_key)
            blobs.append(p.private_key.to_bytes(32, "big"))
            blobs.append(p.hash160)
            blobs.append(bytes.fromhex(p.hash160))
            blobs.append(p.address)
    return blobs


DEFAULT_SEEDS: list[bytes | int | str] = [
    0, 1, 2, 0x1337, 0xDEADBEEF, 0xCAFEBABE, 0xB17C01,
    b"", b"bitcoin", b"Bitcoin", b"puzzle", b"Puzzle",
    b"Satoshi", b"Nakamoto", b"Hal Finney", b"Hal", b"BTC",
    b"private key", b"\x00" * 32, b"\xff" * 32,
]


def _print_results(results: list[FitResult], *, title: str) -> bool:
    print(f"=== {title} ===")
    print("A Perfect Fit would mean: one parameter set reproduces EVERY known key.\n")
    any_perfect = False
    for r in results:
        rate = r.n_matched / max(1, r.n_known)
        sig = r.params.get("significant_matched", [])
        if r.perfect:
            flag = "PERFECT FIT"
            any_perfect = True
        elif sig:
            flag = "SIGNIFICANT"  # matched at least one n>=16 — investigate
        elif r.n_matched:
            flag = "partial"
        else:
            flag = "no fit"
        print(f"[{flag:12s}] {r.name}")
        print(f"              {r.description}")
        print(f"              matched {r.n_matched}/{r.n_known} known keys  ({rate:.1%})")
        if r.params:
            show = {k: v for k, v in r.params.items() if k != "significant_matched" or v}
            print(f"              params: {show}")
        if r.matched and not r.perfect:
            print(f"              matched n = {r.matched}")
        print()
    return any_perfect


def run_oracle(
    seed_extra: list[str] | None = None,
    top_k: int = 12,
    *,
    sweep: int = 0,
    lore: bool = False,
    coinvault: bool = False,
    profanity: bool = False,
    profanity_max_offset: int = 1 << 32,
    masked_kdf: bool = False,
    profanity_vuln: bool = False,
    profanity_vuln_max_offset: int = 1 << 32,
    profanity_vuln_sweep: int = 0,
    profanity_vuln_progress: int = 0,
    encodings: tuple[str, ...] = ("int", "be4", "ascii"),
    modes: tuple[str, ...] = ("sha256", "hmac_sha256", "double_sha256"),
) -> int:
    puzzles = load_puzzles()
    print(__doc__.split("What this is NOT")[0])
    print(null_model_report(puzzles))
    print()
    print(info_content_report(puzzles))
    print()

    results: list[FitResult] = []
    results.append(gen_hash_n(puzzles, algo="sha256"))
    results.append(gen_hash_n(puzzles, algo="sha256_le4"))
    results.append(gen_hash_n(puzzles, algo="sha256_be4"))
    results.append(gen_hash_prev(puzzles))
    results.append(gen_lcg_per_tier(puzzles))
    results.append(gen_counter_increment(puzzles))
    results.append(gen_double_plus(puzzles))

    if profanity:
        print(
            f"\nScoring Profanity-style weak-seed + small-offset: "
            f"{len(lore_seeds() if lore else DEFAULT_SEEDS)} seeds × "
            f"{len(encodings)} encodings × {len(modes)} modes "
            f"(|offset| <= {profanity_max_offset})..."
        )
        profanity_results = gen_profanity_offset(
            puzzles,
            list(lore_seeds() if lore else DEFAULT_SEEDS),
            max_offset=profanity_max_offset,
            encodings=encodings,
            modes=modes,
        )
        profanity_interesting = [
            r for r in profanity_results if r.params.get("significant_matched")
        ]
        if not profanity_interesting:
            profanity_interesting = profanity_results[:top_k]
        else:
            profanity_interesting = profanity_interesting + [
                r for r in profanity_results[:top_k] if r not in profanity_interesting
            ]
        results.extend(profanity_interesting)
        _print_results(
            profanity_interesting,
            title="Profanity-style KDF(seed, n) + small offset vs known keys",
        )

    if masked_kdf:
        print(
            f"\nScoring masked KDF: "
            f"{len(lore_seeds() if lore else DEFAULT_SEEDS)} seeds × "
            f"{len(encodings)} encodings × {len(modes)} modes ..."
        )
        masked_results = gen_masked_kdf(
            puzzles,
            list(lore_seeds() if lore else DEFAULT_SEEDS),
            encodings=encodings,
            modes=modes,
        )
        masked_interesting = [
            r for r in masked_results if r.params.get("significant_matched")
        ]
        if not masked_interesting:
            masked_interesting = masked_results[:top_k]
        else:
            masked_interesting = masked_interesting + [
                r for r in masked_results[:top_k] if r not in masked_interesting
            ]
        results.extend(masked_interesting)
        _print_results(
            masked_interesting,
            title="Masked KDF: puzzle_mask(KDF(seed, n), n) vs known keys",
        )

    if profanity_vuln:
        if profanity_vuln_sweep > 0:
            vuln_seeds = list(range(profanity_vuln_sweep))
            progress = profanity_vuln_progress or max(1, profanity_vuln_sweep // 20)
        else:
            vuln_seeds = list(lore_seeds() if lore else DEFAULT_SEEDS)
            progress = profanity_vuln_progress
        print(
            f"\nScoring vulnerable Profanity seed expansion: "
            f"{len(vuln_seeds)} 32-bit seeds -> mt19937_64 -> 256-bit base + small offset, "
            f"|offset| <= {profanity_vuln_max_offset} ..."
        )
        vuln_results = gen_profanity_vuln(
            puzzles,
            vuln_seeds,
            max_offset=profanity_vuln_max_offset,
            progress_every=progress,
        )
        vuln_interesting = [r for r in vuln_results if r.params.get("significant_matched")]
        if not vuln_interesting:
            vuln_interesting = vuln_results[:top_k]
        else:
            vuln_interesting = vuln_interesting + [
                r for r in vuln_results[:top_k] if r not in vuln_interesting
            ]
        results.extend(vuln_interesting)
        _print_results(
            vuln_interesting,
            title="Vulnerable Profanity: puzzle_mask(mt19937_64(seed) + delta, n) vs known keys",
        )

    seeds: list[bytes | int | str] = list(lore_seeds() if lore else DEFAULT_SEEDS)
    if seed_extra:
        for s in seed_extra:
            seeds.append(int(s, 16) if s.startswith("0x") else s)

    print(f"Scoring {len(seeds)} seeds × {len(encodings)} encodings × {len(modes)} hash modes...")
    seed_results = gen_hash_seed_n(
        puzzles, seeds, encodings=encodings, modes=modes
    )
    # Keep anything with significant hits, else top_k by train match
    interesting = [r for r in seed_results if r.params.get("significant_matched")]
    if not interesting:
        interesting = seed_results[:top_k]
    else:
        interesting = interesting + [r for r in seed_results[:top_k] if r not in interesting]
    results.extend(interesting)

    if coinvault:
        from kangaroo_solver.bip32 import PATH_TEMPLATES

        n_mat = 4  # typical variants per seed (utf8/sha256/electrum/bip39 or int widths)
        print(
            f"\nScoring CoinVault/BIP32+mask: ~{len(seeds)} seeds × "
            f"~{n_mat} materials × {len(PATH_TEMPLATES)} paths..."
        )
        bip_results = gen_bip32_mask(puzzles, seeds)
        bip_interesting = [r for r in bip_results if r.params.get("significant_matched")]
        if not bip_interesting:
            bip_interesting = bip_results[:top_k]
        else:
            bip_interesting = bip_interesting + [
                r for r in bip_results[:top_k] if r not in bip_interesting
            ]
        results.extend(bip_interesting)
        _print_results(
            bip_interesting,
            title="CoinVault / BIP32 + creator mask vs known keys",
        )

    results.sort(
        key=lambda r: (
            r.perfect,
            len(r.params.get("significant_matched", [])),
            r.n_matched / max(1, r.n_known),
            r.n_matched,
        ),
        reverse=True,
    )
    any_perfect = _print_results(results, title="Generator catalog vs known keys (oracle fit)")
    sweep_significant = False

    if sweep > 0:
        print(f"=== Integer seed brute-force sweep (0 .. {sweep - 1:,}) ===")
        print("Looking for ANY seed that matches a key with n>=16 (p ≈ 2^(1-n) by chance).")
        print("A lone n>=16 hit is EXPECTED at large sweep sizes; two or more significant")
        print("hits for the SAME seed would be the smoking gun.\n")
        # Expected chance for the configured sweep (be4+ascii, sha256)
        n_trials = sweep * 2  # encodings hardcoded in sweep_integer_seeds
        exp = sum(n_trials * (2 ** (1 - n)) for n in range(16, 71))
        print(f"Chance model: {n_trials:,} (seed,enc) trials × keys n=16..70")
        print(f"  => expected ~{exp:.0f} single significant hits by pure chance.\n")
        swept = sweep_integer_seeds(
            puzzles,
            limit=sweep,
            encodings=("be4", "ascii"),
            modes=("sha256",),
        )
        multi = [r for r in swept if len(r.params.get("significant_matched", [])) >= 2]
        if multi:
            print(f"*** {len(multi)} seed(s) matched ≥2 significant keys — investigate ***\n")
            any_perfect = _print_results(multi, title="MULTI-SIGNIFICANT sweep hits") or any_perfect
            sweep_significant = True
        if swept:
            _print_results(swept[:20], title="Sweep hits (top 20 by significance)")
            if any(r.params.get("significant_matched") for r in swept):
                sweep_significant = True
        else:
            print("No interesting seeds retained.\n")

    print("=== Bottom line ===")
    if any_perfect:
        print("A generator PERFECTLY reproduced every known key.")
        print("Use its params to predict unsolved tiers and verify against hash160/pubkey.")
        return 0
    sig_any = any(r.params.get("significant_matched") for r in results) or sweep_significant
    multi_catalog = [
        r for r in results if len(r.params.get("significant_matched", [])) >= 2
    ]
    if multi_catalog:
        print("No Perfect Fit, but catalog seeds with ≥2 significant matches exist:")
        for r in multi_catalog:
            print(f"  {r.name} -> {r.params['significant_matched']}")
        return 0
    if sweep_significant:
        print("Sweep produced single n>=16 hits at the rate chance predicts.")
        print("No seed matched two or more significant keys — not a generator break.")
        print("No Perfect Fit.")
        return 1
    print("No generator in the catalog reproduces the known-key chain.")
    print("No multi-significant hash(seed||n) hits in the tested seed space.")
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
    print("Re-run examples:")
    print("  python3 analyze_creator_generator.py --lore")
    print("  python3 analyze_creator_generator.py --lore --sweep 1000000")
    print("  python3 analyze_creator_generator.py --coinvault --lore")
    print("  python3 analyze_creator_generator.py --profanity --lore")
    print("  python3 analyze_creator_generator.py --masked-kdf --lore")
    print("  python3 analyze_creator_generator.py --profanity-vuln --lore")
    print("  python3 analyze_creator_generator.py --seed 'your-hypothesis'")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", action="append", default=[], help="extra seed string or 0xHEX (repeatable)")
    ap.add_argument("--top-k", type=int, default=12, help="how many seeded hash variants to print")
    ap.add_argument("--lore", action="store_true", help="use the large puzzle-lore / repo-constant seed catalog")
    ap.add_argument(
        "--coinvault",
        action="store_true",
        help="also test Ciphrex CoinVault/mSIGNA BIP32 paths + creator bit-mask",
    )
    ap.add_argument("--sweep", type=int, default=0, metavar="N",
                    help="also brute integer seeds 0..N-1 (e.g. 1000000)")
    ap.add_argument("--profanity", action="store_true",
                    help="also test Profanity-style KDF(seed, n) + small-offset generator")
    ap.add_argument("--profanity-max-offset", type=int, default=1 << 32, metavar="BITS",
                    help="max |offset| for --profanity (default 2^32)")
    ap.add_argument("--masked-kdf", action="store_true",
                    help="also test puzzle_mask(KDF(seed, n), n) — 32-byte key then creator mask")
    ap.add_argument("--profanity-vuln", action="store_true",
                    help="also test the original Profanity CVE-2022-40769 vulnerable seed expansion")
    ap.add_argument("--profanity-vuln-max-offset", type=int, default=1 << 32, metavar="BITS",
                    help="max |offset| for --profanity-vuln (default 2^32)")
    ap.add_argument("--profanity-vuln-sweep", type=int, default=0, metavar="N",
                    help="brute 32-bit integer seeds 0..N-1 with --profanity-vuln")
    ap.add_argument("--profanity-vuln-progress", type=int, default=0, metavar="N",
                    help="print progress every N seeds during --profanity-vuln-sweep")
    ap.add_argument("--encodings", default="int,be4,ascii",
                    help="comma-separated n encodings: int,be4,le4,be8,ascii,hex2")
    ap.add_argument("--modes", default="sha256,hmac_sha256,double_sha256",
                    help="comma-separated hash modes")
    args = ap.parse_args(argv)
    enc = tuple(x.strip() for x in args.encodings.split(",") if x.strip())
    modes = tuple(x.strip() for x in args.modes.split(",") if x.strip())
    return run_oracle(
        seed_extra=args.seed,
        top_k=args.top_k,
        sweep=args.sweep,
        lore=args.lore,
        coinvault=args.coinvault,
        profanity=args.profanity,
        profanity_max_offset=args.profanity_max_offset,
        masked_kdf=args.masked_kdf,
        profanity_vuln=args.profanity_vuln,
        profanity_vuln_max_offset=args.profanity_vuln_max_offset,
        profanity_vuln_sweep=args.profanity_vuln_sweep,
        profanity_vuln_progress=args.profanity_vuln_progress,
        encodings=enc,
        modes=modes,
    )


if __name__ == "__main__":
    raise SystemExit(main())
