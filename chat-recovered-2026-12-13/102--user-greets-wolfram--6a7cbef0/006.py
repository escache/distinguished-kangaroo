# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/018.py  SHA256: 99b44c33965bf2ed3d456ee65b01325593c881b0dab9bbe3f457ce2b8b3d3b52
#!/usr/bin/env python3

from ecdsa import curves
import time
import sys

# ============================================================
# BITCOIN PUZZLE #140
#
# EXTENDED INTEGER-STRUCTURE SEARCH
#
# Previously exhausted:
#
#       k = R^e
#
#       e = 7..12
#
#       119,502 candidates
#
#       NO MATCH
#
# This program tests broader deterministic transformations.
# ============================================================


# ============================================================
# TARGET
# ============================================================

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)


# ============================================================
# PUZZLE #140 RANGE
# ============================================================

LO = 1 << 139
HI = (1 << 140) - 1


# ============================================================
# SECP256K1
# ============================================================

curve = curves.SECP256k1
G = curve.generator
N = curve.order


# ============================================================
# SEARCH PARAMETERS
# ============================================================

# Start with the exponents that we already investigated.
EXPONENTS = range(7, 13)

# Binary scaling:
#
#       k = 2^s * ...
#
SCALES = range(-8, 9)

# Translation of the base:
#
#       (R + c)^e
#
SHIFTS = range(-32, 33)

# Small additive offsets:
#
#       ... + b
#
OFFSETS = range(-256, 257)


# ============================================================
# INTEGER ROOTS
# ============================================================

def ceil_nth_root(x, n):

    if x <= 0:
        return 0

    low = 0

    high = 1 << ((x.bit_length() + n - 1) // n)

    while low < high:

        mid = (low + high) // 2

        if mid ** n >= x:
            high = mid
        else:
            low = mid + 1

    return low


def floor_nth_root(x, n):

    r = ceil_nth_root(x, n)

    if r ** n > x:
        return r - 1

    return r


# ============================================================
# COMPRESSED PUBLIC KEY
# ============================================================

def compressed_pubkey(point):

    x = point.x()
    y = point.y()

    if y % 2 == 0:
        prefix = "02"
    else:
        prefix = "03"

    return prefix + f"{x:064x}"


# ============================================================
# EXACT SECP256K1 VERIFICATION
# ============================================================

def verify_private_key(k):

    if k < LO or k > HI:
        return None

    if k <= 0 or k >= N:
        return None

    point = k * G

    pub = compressed_pubkey(point)

    if pub == TARGET:

        return {
            "private_key": k,
            "private_key_hex": f"{k:064x}",
            "public_key": pub,
        }

    return None


# ============================================================
# REPORT MATCH
# ============================================================

def report(result, hypothesis):

    print()
    print("=" * 80)
    print("                    EXACT MATCH")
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
    print("=" * 80)
    print("SEARCH 1")
    print("k = 2^s * R^e")
    print("=" * 80)

    tested = 0

    start = time.time()

    for e in EXPONENTS:

        base_min = ceil_nth_root(LO, e)
        base_max = floor_nth_root(HI, e)

        for s in SCALES:

            if s >= 0:

                multiplier = 1 << s

                # Need:
                #
                # LO <= R^e * multiplier <= HI

                rmin = ceil_nth_root(
                    (LO + multiplier - 1) // multiplier,
                    e
                )

                rmax = floor_nth_root(
                    HI // multiplier,
                    e
                )

            else:

                divisor = 1 << (-s)

                # Integer division model:
                #
                # k = R^e / divisor
                #
                # Only exact divisibility is considered.

                rmin = ceil_nth_root(
                    LO * divisor,
                    e
                )

                rmax = floor_nth_root(
                    HI * divisor,
                    e
                )

            if rmax < rmin:
                continue

            count = rmax - rmin + 1

            print(
                f"e={e:2d} "
                f"s={s:3d} "
                f"R={rmin:,}..{rmax:,} "
                f"count={count:,}"
            )

            for R in range(rmin, rmax + 1):

                power = R ** e

                if s >= 0:

                    k = power << s

                else:

                    divisor = 1 << (-s)

                    if power % divisor != 0:
                        continue

                    k = power // divisor

                tested += 1

                result = verify_private_key(k)

                if result:

                    return report(
                        result,
                        f"k = 2^({s}) * R^{e}, R={R}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 1 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 2
#
# k = (R+c)^e
# ============================================================

def search_shifted_power():

    print()
    print("=" * 80)
    print("SEARCH 2")
    print("k = (R+c)^e")
    print("=" * 80)

    tested = 0

    start = time.time()

    for e in EXPONENTS:

        xmin = ceil_nth_root(LO, e)
        xmax = floor_nth_root(HI, e)

        for c in SHIFTS:

            rmin = xmin - c
            rmax = xmax - c

            if rmin < 1:
                rmin = 1

            if rmax < rmin:
                continue

            for R in range(rmin, rmax + 1):

                x = R + c

                if x <= 0:
                    continue

                k = x ** e

                tested += 1

                result = verify_private_key(k)

                if result:

                    return report(
                        result,
                        f"k = (R+{c})^{e}, R={R}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 2 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 3
#
# k = 2^s * (R+c)^e
# ============================================================

def search_scaled_shifted_power():

    print()
    print("=" * 80)
    print("SEARCH 3")
    print("k = 2^s * (R+c)^e")
    print("=" * 80)

    tested = 0

    start = time.time()

    for e in EXPONENTS:

        for c in SHIFTS:

            # x = R+c must approximately lie in the
            # ordinary root interval.

            xmin = ceil_nth_root(LO, e) - abs(c) - 2
            xmax = floor_nth_root(HI, e) + abs(c) + 2

            xmin = max(1, xmin)

            for R in range(xmin, xmax + 1):

                x = R + c

                if x <= 0:
                    continue

                power = x ** e

                for s in SCALES:

                    if s >= 0:

                        k = power << s

                    else:

                        divisor = 1 << (-s)

                        if power % divisor != 0:
                            continue

                        k = power // divisor

                    # Cheap interval test BEFORE ECC.

                    if k < LO or k > HI:
                        continue

                    tested += 1

                    result = verify_private_key(k)

                    if result:

                        return report(
                            result,
                            (
                                f"k = 2^({s}) * "
                                f"(R+{c})^{e}, R={R}"
                            )
                        )

    elapsed = time.time() - start

    print()
    print("SEARCH 3 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 4
#
# k = 2^s * R^e + b
#
# IMPORTANT:
#
# We do NOT brute-force b for every R.
#
# Instead, because b is small, we first calculate the
# unshifted value and only test values that remain inside
# the Puzzle interval.
# ============================================================

def search_affine_power():

    print()
    print("=" * 80)
    print("SEARCH 4")
    print("k = 2^s * R^e + b")
    print("=" * 80)

    tested = 0

    start = time.time()

    for e in EXPONENTS:

        rmin = ceil_nth_root(LO, e)
        rmax = floor_nth_root(HI, e)

        for s in SCALES:

            for R in range(rmin, rmax + 1):

                power = R ** e

                if s >= 0:

                    base = power << s

                else:

                    divisor = 1 << (-s)

                    if power % divisor != 0:
                        continue

                    base = power // divisor

                # Only offsets that can possibly enter the
                # interval are considered.

                low_b = max(
                    min(OFFSETS),
                    LO - base
                )

                high_b = min(
                    max(OFFSETS),
                    HI - base
                )

                if low_b > high_b:
                    continue

                for b in range(low_b, high_b + 1):

                    k = base + b

                    tested += 1

                    result = verify_private_key(k)

                    if result:

                        return report(
                            result,
                            (
                                f"k = 2^({s}) * "
                                f"R^{e} + {b}, R={R}"
                            )
                        )

    elapsed = time.time() - start

    print()
    print("SEARCH 4 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 5
#
# k = 2^s * (R+c)^e + b
# ============================================================

def search_full_model():

    print()
    print("=" * 80)
    print("SEARCH 5")
    print("k = 2^s * (R+c)^e + b")
    print("=" * 80)

    tested = 0

    start = time.time()

    for e in EXPONENTS:

        for c in SHIFTS:

            xmin = ceil_nth_root(LO, e) - abs(c) - 2
            xmax = floor_nth_root(HI, e) + abs(c) + 2

            xmin = max(1, xmin)

            for R in range(xmin, xmax + 1):

                x = R + c

                if x <= 0:
                    continue

                power = x ** e

                for s in SCALES:

                    if s >= 0:

                        base = power << s

                    else:

                        divisor = 1 << (-s)

                        if power % divisor != 0:
                            continue

                        base = power // divisor

                    # Cheap interval filtering.

                    low_b = max(
                        min(OFFSETS),
                        LO - base
                    )

                    high_b = min(
                        max(OFFSETS),
                        HI - base
                    )

                    if low_b > high_b:
                        continue

                    for b in range(low_b, high_b + 1):

                        k = base + b

                        tested += 1

                        result = verify_private_key(k)

                        if result:

                            return report(
                                result,
                                (
                                    f"k = 2^({s}) * "
                                    f"(R+{c})^{e} + {b}, "
                                    f"R={R}"
                                )
                            )

    elapsed = time.time() - start

    print()
    print("SEARCH 5 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# SEARCH 6
#
# BITWISE TRANSFORMS OF R^e
# ============================================================

def search_bitwise():

    print()
    print("=" * 80)
    print("SEARCH 6")
    print("BITWISE TRANSFORMATIONS")
    print("=" * 80)

    tested = 0

    start = time.time()

    mask140 = (1 << 140) - 1

    for e in EXPONENTS:

        rmin = ceil_nth_root(LO, e)
        rmax = floor_nth_root(HI, e)

        for R in range(rmin, rmax + 1):

            power = R ** e

            candidates = []

            # Identity

            candidates.append(
                ("identity", power)
            )

            # 140-bit complement

            candidates.append(
                (
                    "140-bit complement",
                    (~power) & mask140
                )
            )

            # XOR with all ones

            candidates.append(
                (
                    "XOR 140-bit mask",
                    power ^ mask140
                )
            )

            # XOR with alternating masks

            mask_a = int(
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
                16
            )

            mask_b = int(
                "5555555555555555555555555555555555",
                16
            )

            candidates.append(
                (
                    "XOR AA mask",
                    power ^ mask_a
                )
            )

            candidates.append(
                (
                    "XOR 55 mask",
                    power ^ mask_b
                )
            )

            for name, k in candidates:

                if k < LO or k > HI:
                    continue

                tested += 1

                result = verify_private_key(k)

                if result:

                    return report(
                        result,
                        f"{name} of R^{e}, R={R}"
                    )

    elapsed = time.time() - start

    print()
    print("SEARCH 6 COMPLETE")
    print(f"Candidates: {tested:,}")
    print(f"Time: {elapsed:.2f} sec")
    print("NO MATCH")

    return None


# ============================================================
# MASTER
# ============================================================

def main():

    print()
    print("=" * 80)
    print("BITCOIN PUZZLE #140")
    print("EXTENDED STRUCTURAL SEARCH")
    print("=" * 80)

    print()
    print("TARGET:")
    print(TARGET)

    print()
    print("INTERVAL:")
    print(f"{LO}")
    print("<=")
    print("k")
    print("<=")
    print(f"{HI}")

    print()
    print("SECP256K1 ORDER:")
    print(N)

    print()
    print("Previously tested:")
    print("    k = R^e")
    print("    e = 7..12")
    print("    119,502 candidates")
    print("    NO MATCH")

    print()
    print("Current search:")
    print("    scaled powers")
    print("    shifted powers")
    print("    scaled + shifted powers")
    print("    affine powers")
    print("    combined affine model")
    print("    bitwise transformations")

    overall_start = time.time()

    # --------------------------------------------------------
    # Search order
    #
    # Cheapest / most interpretable first.
    # --------------------------------------------------------

    searches = [

        search_scaled_power,
        search_shifted_power,
        search_scaled_shifted_power,
        search_affine_power,
        search_full_model,
        search_bitwise,

    ]

    for function in searches:

        result = function()

        if result:

            print()
            print("=" * 80)
            print("SEARCH STOPPED")
            print("EXACT MATCH FOUND")
            print("=" * 80)

            return

    elapsed = time.time() - overall_start

    print()
    print()
    print("=" * 80)
    print("FINAL RESULT")
    print("=" * 80)

    print()
    print("NO EXACT MATCH FOUND.")

    print()
    print(
        f"Total elapsed time: {elapsed:.2f} seconds"
    )

    print()
    print("The tested families were:")
    print("  k = 2^s R^e")
    print("  k = (R+c)^e")
    print("  k = 2^s (R+c)^e")
    print("  k = 2^s R^e + b")
    print("  k = 2^s (R+c)^e + b")
    print("  selected bitwise transforms")

    print()
    print("This does NOT prove the puzzle key lacks")
    print("a deterministic construction.")
    print("It only rejects the specific families tested.")


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print()
        print("Search interrupted.")

    except Exception as exc:

        print()
        print("ERROR:")
        print(type(exc).__name__)
        print(str(exc))

        raise
