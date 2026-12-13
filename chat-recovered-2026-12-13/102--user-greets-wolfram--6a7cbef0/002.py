# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/006.py  SHA256: 08c9a641742d6cb764806532f464992fd87bdc9494f358dec129342afad65f6a
#!/usr/bin/env python3

from ecdsa import curves
import time

# ============================================================
# Bitcoin Puzzle #140
# Test hypothesis:
#
#       k = R^e
#
# for e = 7..12
# ============================================================

TARGET_COMPRESSED = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

# Standard Puzzle #140 interval:
#
#       2^139 <= k < 2^140
#
LO = 1 << 139
HI = (1 << 140) - 1

curve = curves.SECP256k1
G = curve.generator
N = curve.order


# ============================================================
# Exact integer roots
# ============================================================

def ceil_nth_root(x, n):
    """Smallest integer r such that r^n >= x."""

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
    """Largest integer r such that r^n <= x."""

    r = ceil_nth_root(x, n)

    if r ** n > x:
        return r - 1

    return r


# ============================================================
# SEC public-key encoding
# ============================================================

def compressed_pubkey(point):

    x = point.x()
    y = point.y()

    prefix = "02" if (y & 1) == 0 else "03"

    return prefix + f"{x:064x}"


def uncompressed_pubkey(point):

    return (
        "04"
        + f"{point.x():064x}"
        + f"{point.y():064x}"
    )


# ============================================================
# Test exponent
# ============================================================

def test_exponent(e):

    rmin = ceil_nth_root(LO, e)
    rmax = floor_nth_root(HI, e)

    count = rmax - rmin + 1

    print()
    print("=" * 72)
    print(f"Exponent e = {e}")
    print(f"R range    = {rmin:,} .. {rmax:,}")
    print(f"Candidates = {count:,}")
    print("=" * 72)

    start = time.time()

    matches = []

    for i, r in enumerate(range(rmin, rmax + 1), 1):

        # ----------------------------------------------------
        # Candidate private scalar
        # ----------------------------------------------------

        k = r ** e

        # Exact range check
        if k < LO or k > HI:
            continue

        # secp256k1 valid scalar check
        if not (1 <= k < N):
            continue

        # ----------------------------------------------------
        # Public point
        # ----------------------------------------------------

        point = k * G

        compressed = compressed_pubkey(point)

        # ----------------------------------------------------
        # Compare compressed public key
        # ----------------------------------------------------

        if compressed == TARGET_COMPRESSED:

            result = {
                "exponent": e,
                "R": r,
                "private_key": k,
                "private_key_hex": f"{k:064x}",
                "compressed_public_key": compressed,
                "uncompressed_public_key":
                    uncompressed_pubkey(point),
            }

            matches.append(result)

            print()
            print("!" * 72)
            print("!!! EXACT MATCH !!!")
            print("!" * 72)

            for key, value in result.items():
                print(f"{key}: {value}")

            print("!" * 72)

            return matches

        # ----------------------------------------------------
        # Progress
        # ----------------------------------------------------

        if i % 1000 == 0:

            elapsed = time.time() - start
            rate = i / elapsed if elapsed else 0

            print(
                f"\r"
                f"e={e} "
                f"{i:,}/{count:,} "
                f"({100*i/count:6.2f}%) "
                f"{rate:,.0f} keys/sec",
                end="",
                flush=True
            )

    elapsed = time.time() - start

    print()
    print(f"Completed e={e}")
    print(f"Time: {elapsed:.2f} seconds")
    print("Result: NO MATCH")

    return matches


# ============================================================
# Main
# ============================================================

def main():

    print()
    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("INTEGER-POWER SEARCH")
    print("=" * 72)

    print()
    print("Target compressed public key:")
    print(TARGET_COMPRESSED)

    print()
    print("Private-key interval:")
    print(f"{LO}")
    print("<=")
    print("k")
    print("<")
    print(1 << 140)

    print()
    print(f"secp256k1 order:")
    print(N)

    print()
    print("Testing:")
    print("k = R^e")
    print("e = 7, 8, 9, 10, 11, 12")

    all_matches = []

    total_candidates = 0

    # Display exact candidate counts first
    print()
    print("-" * 72)
    print("SEARCH RANGES")
    print("-" * 72)

    for e in range(7, 13):

        rmin = ceil_nth_root(LO, e)
        rmax = floor_nth_root(HI, e)
        count = rmax - rmin + 1

        total_candidates += count

        print(
            f"e={e:2d}   "
            f"R={rmin:,} .. {rmax:,}   "
            f"count={count:,}"
        )

    print("-" * 72)
    print(f"TOTAL CANDIDATES: {total_candidates:,}")
    print("-" * 72)

    # ========================================================
    # Run search
    # ========================================================

    for e in range(7, 13):

        matches = test_exponent(e)

        all_matches.extend(matches)

        if matches:
            print()
            print("=" * 72)
            print("SOLUTION FOUND")
            print("=" * 72)

            for match in matches:
                print(match)

            return

    # ========================================================
    # No solution
    # ========================================================

    print()
    print("=" * 72)
    print("FINAL RESULT")
    print("=" * 72)

    print()
    print("NO EXACT MATCH FOUND.")

    print()
    print("Tested:")
    print("  k = R^e")
    print("  e = 7..12")
    print("  2^139 <= k < 2^140")

    print()
    print(f"Candidates tested: {total_candidates:,}")

    print()
    print("The target public key was:")
    print(TARGET_COMPRESSED)

    print("=" * 72)


if __name__ == "__main__":
    main()
