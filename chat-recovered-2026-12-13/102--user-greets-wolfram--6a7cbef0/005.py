# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/014.py  SHA256: f563cd19f6490a887d7862427d816d6d754f941ae75c1f971d54f2149aa4d1bb
#!/usr/bin/env python3

"""
Bitcoin Puzzle #140
Extended deterministic-structure search

TARGET:
    031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640

INTERVAL:
    2^139 <= k < 2^140

Previously tested exhaustively:
    k = R^e
    e = 7..12
    119,502 candidates
    NO MATCH

This program extends the hypothesis family while retaining
exact secp256k1 verification.
"""

from coincurve import PrivateKey
import hashlib
import time
import sys


# ============================================================
# CONSTANTS
# ============================================================

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

TARGET_BYTES = bytes.fromhex(TARGET)

LO = 1 << 139
HI = (1 << 140) - 1

# secp256k1 order
N = int(
    "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141",
    16
)

# ============================================================
# SEARCH CONFIGURATION
# ============================================================

EXPONENTS = range(2, 17)

# Binary scale:
#
#       a = 2^S
#
SCALES = range(-8, 9)

# Translation around R:
#
#       R + c
#
SHIFTS = range(-32, 33)

# Additive offset:
#
#       ... + b
#
OFFSETS = range(-256, 257)


# ============================================================
# EXACT INTEGER ROOTS
# ============================================================

def ceil_root(x, n):

    low = 0
    high = 1 << ((x.bit_length() + n - 1) // n)

    while low < high:

        mid = (low + high) // 2

        if mid ** n >= x:
            high = mid
        else:
            low = mid + 1

    return low


def floor_root(x, n):

    r = ceil_root(x, n)

    if r ** n > x:
        return r - 1

    return r


# ============================================================
# SECP256K1 PUBLIC KEY
# ============================================================

def pubkey(k):

    if not (1 <= k < N):
        return None

    priv = PrivateKey.from_int(k)

    return priv.public_key.format(compressed=True)


# ============================================================
# EXACT TARGET TEST
# ============================================================

def check(k):

    if k < LO or k > HI:
        return None

    if k <= 0 or k >= N:
        return None

    pk = pubkey(k)

    if pk == TARGET_BYTES:

        return {
            "private_key": k,
            "private_key_hex": f"{k:064x}",
            "public_key": pk.hex(),
        }

    return None


# ============================================================
# RESULT HANDLER
# ============================================================

def report(result, hypothesis):

    print()
    print("=" * 80)
    print("!!! EXACT MATCH !!!")
    print("=" * 80)

    print()
    print("Hypothesis:")
    print(hypothesis)

    print()
    print("Private key:")
    print(result["private_key"])

    print()
    print("Private key HEX:")
    print(result["private_key_hex"])

    print()
    print("Compressed public key:")
    print(result["public_key"])

    print()
    print("=" * 80)

    return result


# ============================================================
# SEARCH 1
#
# k = 2^s * R^e
# ============================================================

def search_scaled_power():

    print()
    print("#" * 80)
    print("SEARCH 1: k = 2^s * R^e")
    print("#" * 80)

    tested = 0
    start = time.time()

    for e in EXPONENTS:

        for s in SCALES:

            if s >= 0:
                multiplier = 1 << s
                divisor = 1
            else:
                multiplier = 1
                divisor = 1 << (-s)

            # Derive broad R interval conservatively.
            # For negative s:
            #
            # k = R^e / 2^(-s)
            #
            # equivalent:
            #
            # R^e = k * 2^(-s)

            if s >= 0:

                rmin = ceil_root(
                    (LO + multiplier - 1) // multiplier,
                    e
                )

                rmax = floor_root(
                    HI // multiplier,
                    e
                )

            else:

                factor = divisor

                rmin = ceil_root(
                    LO * factor,
                    e
                )

                rmax = floor_root(
                    HI * factor,
                    e
                )

            if rmax < rmin:
                continue

            count = rmax - rmin + 1

            print(
                f"e={e:2d}, s={s:3d}, "
                f"R={rmin:,}..{rmax:,}, "
                f"candidates={count:,}"
            )

            for r in range(rmin, rmax + 1):

                if s >= 0:
                    k = (r ** e) * multiplier
                else:
                    numerator = r ** e

                    if numerator % divisor:
                        continue

                    k = numerator // divisor

                tested += 1

                result = check(k)

                if result:

                    return report(
                        result,
                        f"k = 2^({s}) * R^{e}, R={r}"
                    )

    elapsed = time.time() - start

    print()
    print(f"SEARCH 1 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 2
#
# k = 2^s * R^e + b
# ============================================================

def search_scaled_affine():

    print()
    print("#" * 80)
    print("SEARCH 2: k = 2^s * R^e + b")
    print("#" * 80)

    tested = 0
    start = time.time()

    for e in range(7, 13):

        rmin = ceil_root(LO, e) - 2
        rmax = floor_root(HI, e) + 2

        for s in SCALES:

            if s >= 0:
                scale = 1 << s
            else:
                scale = 1 / (1 << (-s))

            for r in range(max(1, rmin), rmax + 1):

                power = r ** e

                if s >= 0:
                    base = power << s
                else:
                    divisor = 1 << (-s)

                    if power % divisor:
                        continue

                    base = power // divisor

                # Instead of scanning enormous offsets,
                # derive the exact offset needed for each b.
                for b in OFFSETS:

                    k = base + b

                    tested += 1

                    result = check(k)

                    if result:

                        return report(
                            result,
                            (
                                f"k = 2^({s}) * R^{e} + {b}, "
                                f"R={r}"
                            )
                        )

    elapsed = time.time() - start

    print()
    print("SEARCH 2 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 3
#
# k = (R+c)^e
# ============================================================

def search_shifted_power():

    print()
    print("#" * 80)
    print("SEARCH 3: k = (R + c)^e")
    print("#" * 80)

    tested = 0
    start = time.time()

    for e in range(7, 13):

        base_min = ceil_root(LO, e)
        base_max = floor_root(HI, e)

        for c in SHIFTS:

            rmin = base_min - c
            rmax = base_max - c

            if rmin < 1:
                rmin = 1

            for r in range(rmin, rmax + 1):

                x = r + c

                if x <= 0:
                    continue

                k = x ** e

                tested += 1

                result = check(k)

                if result:

                    return report(
                        result,
                        f"k = (R + {c})^{e}, R={r}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 3 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 4
#
# k = 2^s * (R+c)^e + b
#
# Combined deterministic model.
# ============================================================

def search_combined():

    print()
    print("#" * 80)
    print("SEARCH 4: k = 2^s * (R+c)^e + b")
    print("#" * 80)

    tested = 0
    start = time.time()

    for e in range(7, 13):

        for s in SCALES:

            for c in SHIFTS:

                # Use the unscaled root bounds as a starting
                # point, then give room for c.

                rmin = max(
                    1,
                    ceil_root(LO, e) - abs(c) - 2
                )

                rmax = (
                    floor_root(HI, e)
                    + abs(c)
                    + 2
                )

                for r in range(rmin, rmax + 1):

                    x = r + c

                    if x <= 0:
                        continue

                    power = x ** e

                    if s >= 0:
                        base = power << s
                    else:
                        divisor = 1 << (-s)

                        if power % divisor:
                            continue

                        base = power // divisor

                    # Rather than scan all offsets when
                    # unnecessary, calculate whether a small
                    # offset can put us into the interval.

                    low_b = LO - base
                    high_b = HI - base

                    bmin = max(
                        OFFSETS.start if hasattr(OFFSETS, "start")
                        else -256,
                        low_b
                    )

                    bmax = min(
                        OFFSETS.stop - 1
                        if hasattr(OFFSETS, "stop")
                        else 256,
                        high_b
                    )

                    if bmin > bmax:
                        continue

                    for b in range(bmin, bmax + 1):

                        k = base + b

                        tested += 1

                        result = check(k)

                        if result:

                            return report(
                                result,
                                (
                                    f"k = 2^({s}) * "
                                    f"(R+{c})^{e} + {b}, "
                                    f"R={r}"
                                )
                            )

    elapsed = time.time() - start

    print()
    print("SEARCH 4 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 5
#
# Bit shifts of R^e
#
# k = (R^e << s)
# k = floor(R^e / 2^s)
# ============================================================

def search_bit_shift():

    print()
    print("#" * 80)
    print("SEARCH 5: BIT-SHIFT TRANSFORMATIONS")
    print("#" * 80)

    tested = 0
    start = time.time()

    for e in range(7, 13):

        rmin = ceil_root(LO, e) - 2
        rmax = floor_root(HI, e) + 2

        for r in range(max(1, rmin), rmax + 1):

            power = r ** e

            for s in range(1, 33):

                # Left shift
                k = power << s

                tested += 1

                result = check(k)

                if result:

                    return report(
                        result,
                        f"k = R^{e} << {s}, R={r}"
                    )

                # Right shift
                k = power >> s

                tested += 1

                result = check(k)

                if result:

                    return report(
                        result,
                        f"k = R^{e} >> {s}, R={r}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 5 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 6
#
# Complement / XOR transformations
#
# These are intentionally restricted to the exact bit width
# surrounding the Puzzle #140 interval.
# ============================================================

def search_bitwise():

    print()
    print("#" * 80)
    print("SEARCH 6: BITWISE TRANSFORMATIONS")
    print("#" * 80)

    tested = 0
    start = time.time()

    width = 140

    mask = (1 << width) - 1

    for e in range(7, 13):

        rmin = ceil_root(LO, e) - 2
        rmax = floor_root(HI, e) + 2

        for r in range(max(1, rmin), rmax + 1):

            power = r ** e

            candidates = [

                ("identity", power),

                ("140bit-complement",
                 (~power) & mask),

                ("xor-mask",
                 power ^ mask),

            ]

            for name, k in candidates:

                tested += 1

                result = check(k)

                if result:

                    return report(
                        result,
                        f"{name}(R^{e}), R={r}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 6 COMPLETE")
    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed: {elapsed:.2f}s")
    print("NO MATCH")

    return None


# ============================================================
# MASTER SEARCH
# ============================================================

def main():

    print()
    print("=" * 80)
    print("BITCOIN PUZZLE #140")
    print("EXTENDED DETERMINISTIC-STRUCTURE SEARCH")
    print("=" * 80)

    print()
    print("Target:")
    print(TARGET)

    print()
    print("Interval:")
    print(f"2^139 <= k < 2^140")

    print()
    print("Search families:")
    print("1.  2^s * R^e")
    print("2.  2^s * R^e + b")
    print("3.  (R+c)^e")
    print("4.  2^s * (R+c)^e + b")
    print("5.  bit shifts")
    print("6.  bitwise transformations")

    print()
    print("Starting...")

    searches = [

        ("scaled power", search_scaled_power),

        ("scaled affine", search_scaled_affine),

        ("shifted power", search_shifted_power),

        ("combined", search_combined),

        ("bit shifts", search_bit_shift),

        ("bitwise", search_bitwise),

    ]

    overall_start = time.time()

    for name, function in searches:

        print()
        print()
        print(
            "STARTING SEARCH:",
            name
        )

        result = function()

        if result:

            print()
            print("=" * 80)
            print("SEARCH TERMINATED")
            print("EXACT SOLUTION FOUND")
            print("=" * 80)

            return result

    elapsed = time.time() - overall_start

    print()
    print()
    print("=" * 80)
    print("ALL SEARCH FAMILIES COMPLETE")
    print("=" * 80)

    print()
    print("NO EXACT MATCH FOUND.")

    print()
    print(
        f"Total runtime: {elapsed:.2f} seconds"
    )

    print()
    print(
        "This rules out the tested deterministic "
        "transformation families, but does NOT prove "
        "that the Puzzle #140 key is random."
    )

    return None


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print()
        print("Search interrupted by user.")

    except Exception as exc:

        print()
        print("ERROR:")
        print(type(exc).__name__)
        print(str(exc))

        raise
