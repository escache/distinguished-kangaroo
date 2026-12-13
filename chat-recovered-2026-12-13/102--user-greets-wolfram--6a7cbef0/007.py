# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/020.py  SHA256: 47a8bff0ec7b5fb8aa0a2eb65b0723f3e77c3bb7d13082b62411c2c3253d0912
#!/usr/bin/env python3

"""
Bitcoin Puzzle #140
===================

Deterministic candidate-generation search adapted from the
earlier index-68 sequence experiment.

Target:
    031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640

Puzzle interval:
    2^139 <= k < 2^140

No coincurve required.
Uses:
    ecdsa

Search families:

    1. XOR -> multiply
    2. ADD -> shift
    3. multiply -> XOR
    4. ADD -> multiply
    5. XOR -> add
    6. multiply -> add
    7. shift -> XOR
    8. shift -> ADD
    9. rotate -> XOR
   10. rotate -> ADD

Then applies:

    - horizontal bit-window rotations
    - vertical grid rotations
    - full 140-bit rotations
    - byte rotations
    - nibble rotations
    - bit reversal
    - 140-bit complement
    - XOR masks

All candidates are filtered against the exact Puzzle #140
interval BEFORE elliptic-curve multiplication.
"""

import hashlib
import time

from ecdsa import curves


# ============================================================
# PUZZLE #140
# ============================================================

TARGET_INDEX = 140

TARGET_PUBKEY = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

LO = 1 << 139
HI = (1 << 140) - 1

MASK_140 = (1 << 140) - 1


# ============================================================
# SECP256K1
# ============================================================

curve = curves.SECP256k1
G = curve.generator
N = curve.order


# ============================================================
# PARAMETERS
# ============================================================

FIXED_PRIMES = [
    2, 3, 5, 7, 11,
    13, 17, 19, 23, 29,
]

PRIME_OFFSETS = range(1, 101)

OFFSET_SHIFTS = range(1, 18)

PRIME_SHIFTS = range(1, 33)

MULTIPLIERS = [
    2, 3, 5, 7,
    11, 13, 17,
]

ROTATIONS = range(1, 140)

ADD_OFFSETS = range(-256, 257)


# ============================================================
# PREVIOUS TERM
# ============================================================
#
# Put the known Puzzle #139 scalar here if available.
#
# If your sequence work has a different known predecessor,
# replace this value.
#
# The search can also be run without predecessor dependence
# using BASE_SEED values below.
# ============================================================

PREV_TERM_139 = None


# ============================================================
# BASE SEEDS
# ============================================================

BASE_SEEDS = [
    2 ** 139,
    (2 ** 140) - 1,
]


# ============================================================
# BASIC UTILITIES
# ============================================================

def in_range(k):

    return LO <= k <= HI


def force_140_bits(x):

    x &= MASK_140

    if x.bit_length() < 140:
        x |= (1 << 139)

    return x


def rotl140(x, r):

    r %= 140

    x &= MASK_140

    return (
        ((x << r) & MASK_140)
        |
        (x >> (140 - r))
    )


def rotr140(x, r):

    r %= 140

    x &= MASK_140

    return (
        (x >> r)
        |
        ((x << (140 - r)) & MASK_140)
    )


def reverse_bits_140(x):

    b = format(x, "0140b")

    return int(b[::-1], 2)


# ============================================================
# PUBLIC KEY
# ============================================================

def compressed_pubkey(point):

    x = point.x()
    y = point.y()

    prefix = "02" if y % 2 == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# ECC TEST
# ============================================================

def test_key(k):

    if not in_range(k):
        return False

    if k <= 0 or k >= N:
        return False

    point = k * G

    pub = compressed_pubkey(point)

    return pub == TARGET_PUBKEY


# ============================================================
# CANDIDATE LOGGER
# ============================================================

OUTPUT_FILE = "puzzle140_search.txt"


def log(msg):

    print(msg)

    with open(OUTPUT_FILE, "a") as f:
        f.write(msg + "\n")


# ============================================================
# CANDIDATE GENERATORS
# ============================================================

def generate_candidates(prev):

    for prime in FIXED_PRIMES:

        for prime_offset in PRIME_OFFSETS:

            for offset_shift in OFFSET_SHIFTS:

                offset = prime_offset << offset_shift

                for prime_shift in PRIME_SHIFTS:

                    shifted_prime = prime << prime_shift


                    # ------------------------------------------------
                    # 1. XOR THEN MULTIPLY
                    # ------------------------------------------------

                    for multiplier in MULTIPLIERS:

                        x = (prev ^ shifted_prime) * multiplier

                        yield (
                            "xor_then_multiply",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # ------------------------------------------------
                    # 2. ADD THEN SHIFT
                    # ------------------------------------------------

                    for shift in range(1, 18):

                        x = (prev + shifted_prime) << shift

                        yield (
                            "add_then_shift",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            shift,
                            x
                        )


                    # ------------------------------------------------
                    # 3. MULTIPLY THEN XOR
                    # ------------------------------------------------

                    x = (prev * prime) ^ offset

                    yield (
                        "multiply_then_xor",
                        prime,
                        prime_offset,
                        offset_shift,
                        prime_shift,
                        0,
                        x
                    )


                    # ------------------------------------------------
                    # 4. ADD THEN MULTIPLY
                    # ------------------------------------------------

                    for multiplier in MULTIPLIERS:

                        x = (prev + shifted_prime) * multiplier

                        yield (
                            "add_then_multiply",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # ------------------------------------------------
                    # 5. XOR THEN ADD
                    # ------------------------------------------------

                    x = (prev ^ shifted_prime) + offset

                    yield (
                        "xor_then_add",
                        prime,
                        prime_offset,
                        offset_shift,
                        prime_shift,
                        0,
                        x
                    )


                    # ------------------------------------------------
                    # 6. MULTIPLY THEN ADD
                    # ------------------------------------------------

                    for multiplier in MULTIPLIERS:

                        x = (prev * multiplier) + shifted_prime

                        yield (
                            "multiply_then_add",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # ------------------------------------------------
                    # 7. SHIFT THEN XOR
                    # ------------------------------------------------

                    for shift in range(1, 18):

                        x = (prev << shift) ^ shifted_prime

                        yield (
                            "shift_then_xor",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            shift,
                            x
                        )


                    # ------------------------------------------------
                    # 8. SHIFT THEN ADD
                    # ------------------------------------------------

                    for shift in range(1, 18):

                        x = (prev << shift) + shifted_prime

                        yield (
                            "shift_then_add",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            shift,
                            x
                        )


# ============================================================
# BIT TRANSFORMATIONS
# ============================================================

def bit_transformations(candidate):

    seen = set()

    def emit(name, value):

        value &= MASK_140

        if value in seen:
            return

        seen.add(value)

        if in_range(value):
            yield name, value


    # Identity

    yield from emit(
        "identity",
        candidate
    )


    # Complement

    yield from emit(
        "complement",
        (~candidate) & MASK_140
    )


    # Bit reversal

    yield from emit(
        "bit_reverse",
        reverse_bits_140(candidate)
    )


    # Full rotations

    for r in ROTATIONS:

        yield from emit(
            f"rotl_{r}",
            rotl140(candidate, r)
        )

        yield from emit(
            f"rotr_{r}",
            rotr140(candidate, r)
        )


    # --------------------------------------------------------
    # XOR masks
    # --------------------------------------------------------

    masks = [

        MASK_140,

        int(
            "A" * 35,
            16
        ),

        int(
            "5" * 35,
            16
        ),

        int(
            "F" * 35,
            16
        ),

        int(
            "3" * 35,
            16
        ),

    ]

    for i, mask in enumerate(masks):

        yield from emit(
            f"xor_mask_{i}",
            candidate ^ mask
        )


# ============================================================
# HORIZONTAL WINDOWS
# ============================================================

def horizontal_windows(candidate):

    bits = format(candidate, "0140b")

    window_sizes = [
        5,
        7,
        8,
        10,
        14,
        16,
        20,
        28,
    ]

    for size in window_sizes:

        if size >= 140:
            continue

        for start in range(0, 140 - size + 1):

            window = bits[start:start + size]

            rotated = (
                window[1:] +
                window[:1]
            )

            new_bits = (
                bits[:start] +
                rotated +
                bits[start + size:]
            )

            x = int(new_bits, 2)

            if in_range(x):

                yield (
                    f"H{size}@{start}",
                    x
                )


# ============================================================
# VERTICAL TRANSFORMATIONS
# ============================================================

def vertical_windows(candidate):

    bits = format(candidate, "0140b")

    # Useful factorizations of 140:
    #
    # 4 x 35
    # 5 x 28
    # 7 x 20
    # 10 x 14
    # 14 x 10
    # 20 x 7
    # 28 x 5
    # 35 x 4

    grids = [
        (4, 35),
        (5, 28),
        (7, 20),
        (10, 14),
        (14, 10),
        (20, 7),
        (28, 5),
        (35, 4),
    ]

    for rows, cols in grids:

        matrix = [
            list(bits[r * cols:(r + 1) * cols])
            for r in range(rows)
        ]

        for col in range(cols):

            column = [
                matrix[r][col]
                for r in range(rows)
            ]

            rotated = (
                column[-1:] +
                column[:-1]
            )

            new_matrix = [
                row[:] for row in matrix
            ]

            for r in range(rows):
                new_matrix[r][col] = rotated[r]

            new_bits = "".join(
                "".join(row)
                for row in new_matrix
            )

            x = int(new_bits, 2)

            if in_range(x):

                yield (
                    f"V{rows}x{cols}@{col}",
                    x
                )


# ============================================================
# LOCAL ADDITIVE NEIGHBORHOOD
# ============================================================

def additive_neighbors(candidate):

    for delta in ADD_OFFSETS:

        x = candidate + delta

        if in_range(x):

            yield (
                f"add_{delta}",
                x
            )


# ============================================================
# COMPLETE TRANSFORMATION PIPELINE
# ============================================================

def transformations(candidate):

    seen = set()

    # First-order transformations

    sources = [
        ("base", candidate)
    ]

    for name, x in bit_transformations(candidate):

        sources.append(
            (name, x)
        )

    for name, x in horizontal_windows(candidate):

        sources.append(
            (name, x)
        )

    for name, x in vertical_windows(candidate):

        sources.append(
            (name, x)
        )

    # Deduplicate

    for name, x in sources:

        if x in seen:
            continue

        seen.add(x)

        yield name, x

        # Small additive neighborhood

        for aname, ax in additive_neighbors(x):

            if ax in seen:
                continue

            seen.add(ax)

            yield (
                f"{name}:{aname}",
                ax
            )


# ============================================================
# SEARCH
# ============================================================

def search(prev):

    attempts = 0
    ecc_tests = 0

    start = time.time()

    for (
        variant,
        prime,
        prime_offset,
        offset_shift,
        prime_shift,
        parameter,
        raw_candidate
    ) in generate_candidates(prev):

        candidate = force_140_bits(
            raw_candidate
        )

        if not in_range(candidate):
            continue

        for transform_name, transformed in transformations(candidate):

            attempts += 1

            if not in_range(transformed):
                continue

            ecc_tests += 1

            if ecc_tests % 1000 == 0:

                elapsed = time.time() - start

                rate = (
                    ecc_tests / elapsed
                    if elapsed > 0
                    else 0
                )

                print(
                    f"\rECC tests: {ecc_tests:,} | "
                    f"Generated: {attempts:,} | "
                    f"{rate:,.1f}/sec",
                    end="",
                    flush=True
                )

            if test_key(transformed):

                elapsed = time.time() - start

                log("")
                log("=" * 80)
                log("                    EXACT MATCH")
                log("=" * 80)

                log(
                    f"Variant       : {variant}"
                )

                log(
                    f"Prime         : {prime}"
                )

                log(
                    f"Prime offset  : {prime_offset}"
                )

                log(
                    f"Offset shift  : {offset_shift}"
                )

                log(
                    f"Prime shift   : {prime_shift}"
                )

                log(
                    f"Parameter     : {parameter}"
                )

                log(
                    f"Transformation: {transform_name}"
                )

                log(
                    f"Private key   : {transformed}"
                )

                log(
                    f"Private HEX   : "
                    f"{transformed:064x}"
                )

                log(
                    f"Public key    : {TARGET_PUBKEY}"
                )

                log(
                    f"Elapsed       : {elapsed:.2f}s"
                )

                return transformed

    elapsed = time.time() - start

    log("")
    log("=" * 80)
    log("SEARCH COMPLETE")
    log("=" * 80)

    log(
        f"Generated candidates: {attempts:,}"
    )

    log(
        f"ECC tests: {ecc_tests:,}"
    )

    log(
        f"Elapsed: {elapsed:.2f}s"
    )

    log("NO MATCH")

    return None


# ============================================================
# MAIN
# ============================================================

def main():

    with open(OUTPUT_FILE, "w") as f:

        f.write(
            "Bitcoin Puzzle #140 Extended Search\n"
        )

        f.write(
            "=" * 80 + "\n\n"
        )

        f.write(
            f"Target: {TARGET_PUBKEY}\n"
        )

        f.write(
            f"Interval: 2^139 <= k < 2^140\n\n"
        )


    print("=" * 80)
    print("BITCOIN PUZZLE #140")
    print("EXTENDED SEQUENCE-GENERATION SEARCH")
    print("=" * 80)

    print()
    print("Target:")
    print(TARGET_PUBKEY)

    print()
    print("Interval:")
    print(f"2^139 <= k <= {HI}")

    print()
    print("Previous #139 term:")

    if PREV_TERM_139 is None:

        print(
            "NOT SET"
        )

        print()
        print(
            "Using boundary seeds instead."
        )

        seeds = BASE_SEEDS

    else:

        print(
            hex(PREV_TERM_139)
        )

        seeds = [
            PREV_TERM_139
        ]


    overall_start = time.time()

    for seed_number, seed in enumerate(
        seeds,
        1
    ):

        print()
        print("=" * 80)
        print(
            f"SEED {seed_number}"
        )
        print("=" * 80)

        print(
            f"Seed: {hex(seed)}"
        )

        result = search(seed)

        if result is not None:

            print()
            print("=" * 80)
            print("PUZZLE #140 SOLVED")
            print("=" * 80)

            print()
            print(
                f"Private key decimal: {result}"
            )

            print(
                f"Private key hex: "
                f"{result:064x}"
            )

            return


    elapsed = time.time() - overall_start

    print()
    print("=" * 80)
    print("FINAL RESULT")
    print("=" * 80)

    print(
        "No exact match found in the tested"
    )

    print(
        "candidate-generation families."
    )

    print(
        f"Total runtime: {elapsed:.2f}s"
    )


if __name__ == "__main__":

    main()
