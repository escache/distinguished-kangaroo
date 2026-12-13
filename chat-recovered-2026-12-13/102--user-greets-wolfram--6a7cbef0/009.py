# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/025.py  SHA256: af0fa71235a260dbd696c884732210fcb6eefe6bea676b87f539721337c8c23e
#!/usr/bin/env python3

"""
BITCOIN PUZZLE #140
EXTENDED DETERMINISTIC CANDIDATE SEARCH

Target compressed public key:

031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640

Puzzle interval:

    2^139 <= k < 2^140

Dependencies:

    pip install ecdsa

NO coincurve required.

Search families:

    1. xor_then_multiply
    2. add_then_shift
    3. multiply_then_xor
    4. add_then_multiply
    5. xor_then_add
    6. multiply_then_add
    7. shift_then_xor
    8. shift_then_add

Transformations:

    - 140-bit rotations
    - bit reversal
    - complement
    - XOR masks
    - horizontal windows
    - vertical grid rotations
    - additive neighborhood

Every surviving candidate is checked against the exact
compressed secp256k1 public key.

IMPORTANT:
The execution environment used previously does not support:

    print(..., end=...)
    print(..., flush=...)

Therefore this program intentionally does not use them.
"""


# ============================================================
# IMPORTS
# ============================================================

import hashlib
import time

from ecdsa import curves


# ============================================================
# TARGET
# ============================================================

TARGET_INDEX = 140

TARGET_PUBKEY = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)


# ============================================================
# PUZZLE #140 INTERVAL
# ============================================================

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
# SEARCH PARAMETERS
# ============================================================

FIXED_PRIMES = [
    2,
    3,
    5,
    7,
    11,
    13,
    17,
    19,
    23,
    29,
]


PRIME_OFFSETS = range(1, 101)


OFFSET_SHIFTS = range(1, 18)


PRIME_SHIFTS = range(1, 33)


MULTIPLIERS = [
    2,
    3,
    5,
    7,
    11,
    13,
    17,
]


ROTATIONS = range(1, 140)


ADD_OFFSETS = range(-256, 257)


# ============================================================
# PREVIOUS SEQUENCE TERM
# ============================================================
#
# IMPORTANT:
#
# If you know the actual #139 private scalar, put it here.
#
# Example:
#
# PREV_TERM_139 = 0x1234...
#
# If left as None, the program uses the boundary seeds below.
# ============================================================

PREV_TERM_139 = None


# ============================================================
# FALLBACK SEEDS
# ============================================================

BASE_SEEDS = [
    1 << 139,
    (1 << 140) - 1,
]


# ============================================================
# OUTPUT
# ============================================================

OUTPUT_FILE = "puzzle140_search.txt"


# ============================================================
# RANGE CHECK
# ============================================================

def in_range(k):

    return (
        LO <= k <= HI
    )


# ============================================================
# FORCE VALUE INTO 140-BIT SPACE
# ============================================================

def force_140_bits(x):

    x &= MASK_140

    if x.bit_length() < 140:

        x |= (
            1 << 139
        )

    return x


# ============================================================
# 140-BIT ROTATION
# ============================================================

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


# ============================================================
# BIT REVERSAL
# ============================================================

def reverse_bits_140(x):

    bits = format(
        x,
        "0140b"
    )

    return int(
        bits[::-1],
        2
    )


# ============================================================
# COMPRESSED SEC1 PUBLIC KEY
# ============================================================

def compressed_pubkey(point):

    x = point.x()

    y = point.y()

    if y % 2 == 0:

        prefix = "02"

    else:

        prefix = "03"

    return (
        prefix +
        f"{x:064x}"
    )


# ============================================================
# EXACT PUBLIC-KEY TEST
# ============================================================

def test_key(k):

    if not in_range(k):

        return False

    if k <= 0:

        return False

    if k >= N:

        return False

    point = k * G

    pub = compressed_pubkey(
        point
    )

    return (
        pub == TARGET_PUBKEY
    )


# ============================================================
# LOGGER
# ============================================================

def log(message):

    print(message)

    with open(
        OUTPUT_FILE,
        "a"
    ) as f:

        f.write(
            message + "\n"
        )


# ============================================================
# CANDIDATE GENERATOR
# ============================================================

def generate_candidates(prev):

    for prime in FIXED_PRIMES:

        for prime_offset in PRIME_OFFSETS:

            for offset_shift in OFFSET_SHIFTS:

                offset = (
                    prime_offset
                    << offset_shift
                )

                for prime_shift in PRIME_SHIFTS:

                    shifted_prime = (
                        prime
                        << prime_shift
                    )


                    # =================================================
                    # 1. XOR -> MULTIPLY
                    # =================================================

                    for multiplier in MULTIPLIERS:

                        x = (
                            prev
                            ^ shifted_prime
                        )

                        x *= multiplier

                        yield (
                            "xor_then_multiply",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # =================================================
                    # 2. ADD -> SHIFT
                    # =================================================

                    for shift in range(
                        1,
                        18
                    ):

                        x = (
                            prev
                            + shifted_prime
                        )

                        x <<= shift

                        yield (
                            "add_then_shift",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            shift,
                            x
                        )


                    # =================================================
                    # 3. MULTIPLY -> XOR
                    # =================================================

                    x = (
                        prev * prime
                    ) ^ offset

                    yield (
                        "multiply_then_xor",
                        prime,
                        prime_offset,
                        offset_shift,
                        prime_shift,
                        0,
                        x
                    )


                    # =================================================
                    # 4. ADD -> MULTIPLY
                    # =================================================

                    for multiplier in MULTIPLIERS:

                        x = (
                            prev
                            + shifted_prime
                        )

                        x *= multiplier

                        yield (
                            "add_then_multiply",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # =================================================
                    # 5. XOR -> ADD
                    # =================================================

                    x = (
                        prev
                        ^ shifted_prime
                    )

                    x += offset

                    yield (
                        "xor_then_add",
                        prime,
                        prime_offset,
                        offset_shift,
                        prime_shift,
                        0,
                        x
                    )


                    # =================================================
                    # 6. MULTIPLY -> ADD
                    # =================================================

                    for multiplier in MULTIPLIERS:

                        x = (
                            prev
                            * multiplier
                        )

                        x += shifted_prime

                        yield (
                            "multiply_then_add",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            multiplier,
                            x
                        )


                    # =================================================
                    # 7. SHIFT -> XOR
                    # =================================================

                    for shift in range(
                        1,
                        18
                    ):

                        x = (
                            prev << shift
                        )

                        x ^= shifted_prime

                        yield (
                            "shift_then_xor",
                            prime,
                            prime_offset,
                            offset_shift,
                            prime_shift,
                            shift,
                            x
                        )


                    # =================================================
                    # 8. SHIFT -> ADD
                    # =================================================

                    for shift in range(
                        1,
                        18
                    ):

                        x = (
                            prev << shift
                        )

                        x += shifted_prime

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


    def emit(
        name,
        value
    ):

        value &= MASK_140

        if value in seen:

            return

        seen.add(value)

        if in_range(value):

            yield (
                name,
                value
            )


    # --------------------------------------------------------
    # Identity
    # --------------------------------------------------------

    yield from emit(
        "identity",
        candidate
    )


    # --------------------------------------------------------
    # Complement
    # --------------------------------------------------------

    yield from emit(
        "complement",
        (~candidate)
        & MASK_140
    )


    # --------------------------------------------------------
    # Reverse
    # --------------------------------------------------------

    yield from emit(
        "bit_reverse",
        reverse_bits_140(
            candidate
        )
    )


    # --------------------------------------------------------
    # Rotations
    # --------------------------------------------------------

    for r in ROTATIONS:

        yield from emit(
            "rotl_" + str(r),
            rotl140(
                candidate,
                r
            )
        )

        yield from emit(
            "rotr_" + str(r),
            rotr140(
                candidate,
                r
            )
        )


    # --------------------------------------------------------
    # Structured masks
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


    for i, mask in enumerate(
        masks
    ):

        yield from emit(
            "xor_mask_" + str(i),
            candidate ^ mask
        )


# ============================================================
# HORIZONTAL WINDOW TRANSFORMATIONS
# ============================================================

def horizontal_windows(candidate):

    bits = format(
        candidate,
        "0140b"
    )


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


        for start in range(
            0,
            140 - size + 1
        ):

            window = bits[
                start:
                start + size
            ]


            rotated = (
                window[1:]
                +
                window[:1]
            )


            new_bits = (
                bits[:start]
                +
                rotated
                +
                bits[
                    start + size:
                ]
            )


            x = int(
                new_bits,
                2
            )


            if in_range(x):

                yield (
                    "H"
                    + str(size)
                    + "@"
                    + str(start),
                    x
                )


# ============================================================
# VERTICAL GRID TRANSFORMATIONS
# ============================================================

def vertical_windows(candidate):

    bits = format(
        candidate,
        "0140b"
    )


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

            list(
                bits[
                    r * cols:
                    (r + 1) * cols
                ]
            )

            for r in range(rows)
        ]


        for col in range(cols):

            column = [

                matrix[r][col]

                for r in range(rows)
            ]


            rotated = (

                column[-1:]
                +
                column[:-1]
            )


            new_matrix = [

                row[:]

                for row in matrix
            ]


            for r in range(rows):

                new_matrix[r][col] = (
                    rotated[r]
                )


            new_bits = "".join(

                "".join(row)

                for row in new_matrix
            )


            x = int(
                new_bits,
                2
            )


            if in_range(x):

                yield (
                    "V"
                    + str(rows)
                    + "x"
                    + str(cols)
                    + "@"
                    + str(col),
                    x
                )


# ============================================================
# ADDITIVE NEIGHBORHOOD
# ============================================================

def additive_neighbors(candidate):

    for delta in ADD_OFFSETS:

        x = (
            candidate
            + delta
        )

        if in_range(x):

            yield (
                "add_" + str(delta),
                x
            )


# ============================================================
# COMBINED TRANSFORMATIONS
# ============================================================

def transformations(candidate):

    seen = set()


    sources = [

        (
            "base",
            candidate
        )
    ]


    for name, x in bit_transformations(
        candidate
    ):

        sources.append(
            (
                name,
                x
            )
        )


    for name, x in horizontal_windows(
        candidate
    ):

        sources.append(
            (
                name,
                x
            )
        )


    for name, x in vertical_windows(
        candidate
    ):

        sources.append(
            (
                name,
                x
            )
        )


    for name, x in sources:

        if x in seen:

            continue

        seen.add(x)

        yield (
            name,
            x
        )


        # ----------------------------------------------------
        # Small additive neighborhood
        # ----------------------------------------------------

        for aname, ax in additive_neighbors(
            x
        ):

            if ax in seen:

                continue

            seen.add(ax)

            yield (
                name
                + ":"
                + aname,
                ax
            )


# ============================================================
# MAIN SEARCH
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


        # ----------------------------------------------------
        # Normalize candidate to 140 bits
        # ----------------------------------------------------

        candidate = force_140_bits(
            raw_candidate
        )


        if not in_range(
            candidate
        ):

            continue


        # ----------------------------------------------------
        # Transform candidate
        # ----------------------------------------------------

        for (
            transform_name,
            transformed
        ) in transformations(
            candidate
        ):


            attempts += 1


            if not in_range(
                transformed
            ):

                continue


            ecc_tests += 1


            # ------------------------------------------------
            # PROGRESS
            #
            # No end=
            # No flush=
            # ------------------------------------------------

            if ecc_tests % 10000 == 0:

                elapsed = (
                    time.time()
                    - start
                )


                if elapsed > 0:

                    rate = (
                        ecc_tests
                        / elapsed
                    )

                else:

                    rate = 0


                print(
                    "Progress:",
                    f"{ecc_tests:,}",
                    "ECC tests |",
                    f"{attempts:,}",
                    "generated |",
                    f"{rate:,.1f}/sec"
                )


            # ------------------------------------------------
            # EXACT SECP256K1 TEST
            # ------------------------------------------------

            if test_key(
                transformed
            ):

                elapsed = (
                    time.time()
                    - start
                )


                log("")
                log("=" * 80)
                log(
                    "                    EXACT MATCH"
                )
                log("=" * 80)


                log(
                    "Variant       : "
                    + str(variant)
                )

                log(
                    "Prime         : "
                    + str(prime)
                )

                log(
                    "Prime offset  : "
                    + str(prime_offset)
                )

                log(
                    "Offset shift  : "
                    + str(offset_shift)
                )

                log(
                    "Prime shift   : "
                    + str(prime_shift)
                )

                log(
                    "Parameter     : "
                    + str(parameter)
                )

                log(
                    "Transformation: "
                    + str(transform_name)
                )

                log(
                    "Private key   : "
                    + str(transformed)
                )

                log(
                    "Private HEX   : "
                    + format(
                        transformed,
                        "064x"
                    )
                )

                log(
                    "Public key    : "
                    + TARGET_PUBKEY
                )

                log(
                    "Elapsed       : "
                    + f"{elapsed:.2f}s"
                )


                return transformed


    # ========================================================
    # SEARCH FINISHED
    # ========================================================

    elapsed = (
        time.time()
        - start
    )


    log("")
    log("=" * 80)
    log("SEARCH COMPLETE")
    log("=" * 80)


    log(
        "Generated candidates: "
        + f"{attempts:,}"
    )


    log(
        "ECC tests: "
        + f"{ecc_tests:,}"
    )


    log(
        "Elapsed: "
        + f"{elapsed:.2f}s"
    )


    log(
        "NO MATCH"
    )


    return None


# ============================================================
# MAIN
# ============================================================

def main():

    # --------------------------------------------------------
    # Initialize log
    # --------------------------------------------------------

    with open(
        OUTPUT_FILE,
        "w"
    ) as f:

        f.write(
            "Bitcoin Puzzle #140 "
            "Extended Search\n"
        )

        f.write(
            "=" * 80
            + "\n\n"
        )

        f.write(
            "Target:\n"
            + TARGET_PUBKEY
            + "\n\n"
        )

        f.write(
            "Interval:\n"
        )

        f.write(
            "2^139 <= k < 2^140\n\n"
        )


    # --------------------------------------------------------
    # Header
    # --------------------------------------------------------

    print("=" * 80)

    print(
        "BITCOIN PUZZLE #140"
    )

    print(
        "EXTENDED DETERMINISTIC "
        "CANDIDATE SEARCH"
    )

    print("=" * 80)


    print()

    print(
        "Target compressed public key:"
    )

    print(
        TARGET_PUBKEY
    )


    print()

    print(
        "Private-key interval:"
    )

    print(
        "2^139 <= k < 2^140"
    )


    print()

    print(
        "LO:"
    )

    print(
        LO
    )


    print()

    print(
        "HI:"
    )

    print(
        HI
    )


    print()

    print(
        "secp256k1 order:"
    )

    print(
        N
    )


    print()

    print(
        "No coincurve required."
    )

    print(
        "Using ecdsa.secp256k1."
    )


    # --------------------------------------------------------
    # Determine seeds
    # --------------------------------------------------------

    if PREV_TERM_139 is not None:

        seeds = [
            (
                "PREV_TERM_139",
                PREV_TERM_139
            )
        ]

    else:

        seeds = [

            (
                "LOW_BOUNDARY",
                1 << 139
            ),

            (
                "HIGH_BOUNDARY",
                (1 << 140) - 1
            ),

        ]


    # --------------------------------------------------------
    # Run
    # --------------------------------------------------------

    overall_start = time.time()


    for seed_number, (
        seed_name,
        seed
    ) in enumerate(
        seeds,
        1
    ):


        print()

        print("=" * 80)

        print(
            "SEED "
            + str(seed_number)
            + " / "
            + str(len(seeds))
        )

        print("=" * 80)


        print(
            "Seed name:"
        )

        print(
            seed_name
        )


        print(
            "Seed:"
        )

        print(
            hex(seed)
        )


        result = search(
            seed
        )


        if result is not None:


            print()

            print("=" * 80)

            print(
                "PUZZLE #140 SOLVED"
            )

            print("=" * 80)


            print()

            print(
                "Private key decimal:"
            )

            print(
                result
            )


            print()

            print(
                "Private key hexadecimal:"
            )

            print(
                format(
                    result,
                    "064x"
                )
            )


            print()

            print(
                "Compressed public key:"
            )

            print(
                TARGET_PUBKEY
            )


            return


    # --------------------------------------------------------
    # Final result
    # --------------------------------------------------------

    elapsed = (
        time.time()
        - overall_start
    )


    print()

    print("=" * 80)

    print(
        "FINAL SEARCH RESULT"
    )

    print("=" * 80)


    print()

    print(
        "NO EXACT MATCH FOUND."
    )


    print()

    print(
        "The tested candidate families were:"
    )

    print(
        "  k = XOR -> multiply"
    )

    print(
        "  k = ADD -> shift"
    )

    print(
        "  k = multiply -> XOR"
    )

    print(
        "  k = ADD -> multiply"
    )

    print(
        "  k = XOR -> ADD"
    )

    print(
        "  k = multiply -> ADD"
    )

    print(
        "  k = shift -> XOR"
    )

    print(
        "  k = shift -> ADD"
    )


    print()

    print(
        "Additional transformations:"
    )

    print(
        "  140-bit rotations"
    )

    print(
        "  bit reversal"
    )

    print(
        "  complement"
    )

    print(
        "  structured XOR masks"
    )

    print(
        "  horizontal windows"
    )

    print(
        "  vertical grids"
    )

    print(
        "  additive neighborhoods"
    )


    print()

    print(
        "Total runtime:"
    )

    print(
        f"{elapsed:.2f} seconds"
    )


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":

    main()
