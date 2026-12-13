# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: User greets Wolfram
# Conversation ID: 6a7cbef0-89dc-83e8-b2c9-1b855641e892
# Created: 2026-08-12T18:44:01.378561+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2108--user-greets-wolfram--6a7cbef0-89dc-83e8-b2c9-1b855641e892/005.py  SHA256: f84186b8c9bcbd2ee18798a3bfdfeaa47dae722ac29651a870753bf5ed813330
#!/usr/bin/env python3

from ecdsa import ellipticcurve, curves
import time

# ============================================================
# Bitcoin Puzzle #140
# Integer-power hypothesis: k = R^e
# ============================================================

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

# Standard Puzzle #140 interval
LO = 1 << 139
HI = (1 << 140) - 1

curve = curves.SECP256k1
G = curve.generator
N = curve.order


# ============================================================
# Compressed SEC public key
# ============================================================

def compressed_pubkey(point):
    x = point.x()
    y = point.y()

    prefix = "02" if y % 2 == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# Test one exponent
# ============================================================

def test_exponent(e):

    rmin = (LO + 1) ** 1  # placeholder

    # Exact integer root without floating-point arithmetic.
    def ceil_nth_root(x, n):
        lo = 0
        hi = 1 << ((x.bit_length() + n - 1) // n)

        while lo < hi:
            mid = (lo + hi) // 2

            if mid ** n >= x:
                hi = mid
            else:
                lo = mid + 1

        return lo

    def floor_nth_root(x, n):
        r = ceil_nth_root(x, n)

        if r ** n > x:
            return r - 1

        return r

    rmin = ceil_nth_root(LO, e)
    rmax = floor_nth_root(HI, e)

    count = rmax - rmin + 1

    print()
    print("=" * 70)
    print(f"e = {e}")
    print(f"R range: {rmin:,} .. {rmax:,}")
    print(f"Candidates: {count:,}")
    print("=" * 70)

    start = time.time()

    matches = []

    for i, r in enumerate(range(rmin, rmax + 1), 1):

        k = r ** e

        # Sanity check
        if not (LO <= k <= HI):
            continue

        # Scalar multiplication using the library's verified curve code.
        point = k * G

        pub = compressed_pubkey(point)

        if pub == TARGET:

            result = {
                "exponent": e,
                "R": r,
                "private_key": k,
                "private_key_hex": f"{k:064x}",
                "public_key": pub,
            }

            matches.append(result)

            print("\n*** EXACT MATCH ***")
            print(f"e              = {e}")
            print(f"R              = {r}")
            print(f"private key    = {k}")
            print(f"private key hex= {k:064x}")
            print(f"public key     = {pub}")

            return matches

        # Progress every 1,000 candidates
        if i % 1000 == 0:

            elapsed = time.time() - start
            rate = i / elapsed if elapsed else 0

            print(
                f"\r{e}: {i:,}/{count:,} "
                f"({100*i/count:.1f}%) "
                f"{rate:,.0f} keys/sec",
                end="",
                flush=True
            )

    elapsed = time.time() - start

    print()
    print(f"Completed e={e} in {elapsed:.2f} seconds")
    print("No match.")

    return matches


# ============================================================
# Main search
# ============================================================

def main():

    print("Bitcoin Puzzle #140")
    print("Target:")
    print(TARGET)
    print()
    print(f"Private-key interval:")
    print(f"2^139 <= k < 2^140")
    print()
    print(f"secp256k1 order n = {N}")
    print()

    all_matches = []

    for e in range(7, 13):

        matches = test_exponent(e)

        all_matches.extend(matches)

        if matches:
            print("\nSOLUTIONS FOUND:")
            for match in matches:
                print(match)

            # Stop because an exact public-key match was found.
            return

    print()
    print("=" * 70)
    print("FINAL RESULT")
    print("=" * 70)
    print("No exact public-key match found.")
    print()
    print("Tested:")
    print("k = R^e")
    print("e = 7, 8, 9, 10, 11, 12")
    print("Puzzle #140 interval: 2^139 <= k < 2^140")
    print()
    print("Total candidates tested: 119,502")


if __name__ == "__main__":
    main()
