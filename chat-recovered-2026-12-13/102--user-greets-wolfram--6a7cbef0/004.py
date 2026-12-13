# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/012.py  SHA256: daf690d8e5aac50b549f1474e14d73f06230c7c52ee38c3fcb765ac1ccaa0c47
#!/usr/bin/env python3

from ecdsa import curves
import time

# ============================================================
# BITCOIN PUZZLE #140
#
# Integer-power hypothesis:
#
#                 k = R^e
#
# Test:
#                 e = 7, 8, 9, 10, 11, 12
#
# Standard Puzzle #140 interval:
#
#                 2^139 <= k < 2^140
# ============================================================


# ============================================================
# TARGET
# ============================================================

TARGET_COMPRESSED = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)


# ============================================================
# PUZZLE RANGE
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
# EXACT INTEGER ROOT FUNCTIONS
# ============================================================

def ceil_nth_root(x, n):
    """
    Return the smallest integer r such that:

        r^n >= x

    Uses integer arithmetic only.
    No floating point.
    """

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
    """
    Return the largest integer r such that:

        r^n <= x
    """

    r = ceil_nth_root(x, n)

    if r ** n > x:
        return r - 1

    return r


# ============================================================
# COMPRESSED SEC PUBLIC KEY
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
# UNCOMPRESSED SEC PUBLIC KEY
# ============================================================

def uncompressed_pubkey(point):

    return (
        "04"
        + f"{point.x():064x}"
        + f"{point.y():064x}"
    )


# ============================================================
# TEST ONE EXPONENT
# ============================================================

def test_exponent(e):

    # --------------------------------------------------------
    # Calculate exact R range
    # --------------------------------------------------------

    rmin = ceil_nth_root(LO, e)
    rmax = floor_nth_root(HI, e)

    count = rmax - rmin + 1

    print()
    print("=" * 72)
    print(f"EXPONENT e = {e}")
    print("=" * 72)

    print(f"R minimum : {rmin:,}")
    print(f"R maximum : {rmax:,}")
    print(f"Candidates: {count:,}")

    print()
    print("Beginning search...")

    start = time.time()

    tested = 0

    # --------------------------------------------------------
    # Search
    # --------------------------------------------------------

    for r in range(rmin, rmax + 1):

        # ----------------------------------------------------
        # Candidate private scalar
        # ----------------------------------------------------

        k = r ** e

        # ----------------------------------------------------
        # Exact Puzzle #140 interval check
        # ----------------------------------------------------

        if k < LO or k > HI:
            continue

        # ----------------------------------------------------
        # secp256k1 scalar validity
        # ----------------------------------------------------

        if k <= 0 or k >= N:
            continue

        tested += 1

        # ----------------------------------------------------
        # Calculate public point
        # ----------------------------------------------------

        point = k * G

        # ----------------------------------------------------
        # Compressed public key
        # ----------------------------------------------------

        compressed = compressed_pubkey(point)

        # ----------------------------------------------------
        # Compare target
        # ----------------------------------------------------

        if compressed == TARGET_COMPRESSED:

            elapsed = time.time() - start

            print()
            print()
            print("#" * 72)
            print("### EXACT MATCH FOUND ###")
            print("#" * 72)

            print()
            print(f"Exponent e:")
            print(e)

            print()
            print(f"R:")
            print(r)

            print()
            print(f"Private key:")
            print(k)

            print()
            print(f"Private key HEX:")
            print(f"{k:064x}")

            print()
            print("Compressed public key:")
            print(compressed)

            print()
            print("Uncompressed public key:")
            print(uncompressed_pubkey(point))

            print()
            print(f"Candidates tested: {tested:,}")
            print(f"Elapsed time: {elapsed:.2f} seconds")

            print()
            print("#" * 72)

            return {
                "match": True,
                "e": e,
                "R": r,
                "private_key": k,
                "private_key_hex": f"{k:064x}",
                "compressed_public_key": compressed,
                "uncompressed_public_key":
                    uncompressed_pubkey(point),
                "tested": tested,
                "elapsed": elapsed,
            }

        # ----------------------------------------------------
        # Simple progress output
        #
        # No end= or flush= so this works in restricted
        # Python environments.
        # ----------------------------------------------------

        if tested % 1000 == 0:

            elapsed = time.time() - start

            if elapsed > 0:
                rate = tested / elapsed
            else:
                rate = 0

            percent = 100 * tested / count

            print(
                f"Progress e={e}: "
                f"{tested:,}/{count:,} "
                f"({percent:.2f}%) "
                f"{rate:,.0f} candidates/sec"
            )

    # --------------------------------------------------------
    # No match
    # --------------------------------------------------------

    elapsed = time.time() - start

    print()
    print("-" * 72)
    print(f"e={e} COMPLETE")
    print("-" * 72)

    print(f"Candidates tested: {tested:,}")
    print(f"Elapsed time:      {elapsed:.2f} seconds")
    print("Result:            NO MATCH")

    return {
        "match": False,
        "e": e,
        "R_min": rmin,
        "R_max": rmax,
        "candidates": count,
        "tested": tested,
        "elapsed": elapsed,
    }


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("INTEGER-POWER HYPOTHESIS SEARCH")
    print("=" * 72)

    print()
    print("Target compressed public key:")
    print(TARGET_COMPRESSED)

    print()
    print("Private-key interval:")
    print(f"2^139 <= k < 2^140")

    print()
    print("LO:")
    print(LO)

    print()
    print("HI:")
    print(HI)

    print()
    print("secp256k1 order:")
    print(N)

    print()
    print("Testing:")
    print("k = R^e")
    print("e = 7, 8, 9, 10, 11, 12")

    # ========================================================
    # Calculate all ranges first
    # ========================================================

    print()
    print("=" * 72)
    print("SEARCH RANGES")
    print("=" * 72)

    total_candidates = 0

    ranges = {}

    for e in range(7, 13):

        rmin = ceil_nth_root(LO, e)
        rmax = floor_nth_root(HI, e)

        count = rmax - rmin + 1

        ranges[e] = (rmin, rmax, count)

        total_candidates += count

        print(
            f"e={e:2d}   "
            f"R={rmin:,} .. {rmax:,}   "
            f"count={count:,}"
        )

    print("-" * 72)

    print(
        f"TOTAL CANDIDATES: {total_candidates:,}"
    )

    print("=" * 72)

    # ========================================================
    # Search each exponent
    # ========================================================

    results = []

    overall_start = time.time()

    for e in range(7, 13):

        result = test_exponent(e)

        results.append(result)

        # ----------------------------------------------------
        # Stop immediately if an exact match is found
        # ----------------------------------------------------

        if result["match"]:

            print()
            print("=" * 72)
            print("SOLUTION FOUND")
            print("=" * 72)

            print(result)

            return

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    overall_elapsed = time.time() - overall_start

    print()
    print()
    print("=" * 72)
    print("FINAL SEARCH RESULT")
    print("=" * 72)

    print()

    for result in results:

        e = result["e"]

        if result["match"]:

            print(
                f"e={e}: EXACT MATCH"
            )

        else:

            print(
                f"e={e}: NO MATCH "
                f"({result['tested']:,} candidates)"
            )

    print()
    print(f"Total candidate space: {total_candidates:,}")

    print(
        f"Total elapsed time: {overall_elapsed:.2f} seconds"
    )

    print()
    print("Hypothesis tested:")
    print("    k = R^e")

    print()
    print("Exponents:")
    print("    e = 7, 8, 9, 10, 11, 12")

    print()
    print("Puzzle interval:")
    print("    2^139 <= k < 2^140")

    print()
    print("Target:")
    print(TARGET_COMPRESSED)

    print()
    print("=" * 72)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()
