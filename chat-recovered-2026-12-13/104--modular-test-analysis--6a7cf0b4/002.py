# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Modular test analysis
# Conversation ID: 6a7cf0b4-585c-83e8-b7e3-f1894661c6be
# Created: 2026-08-12T22:16:24.604725+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2110--modular-test-analysis--6a7cf0b4-585c-83e8-b7e3-f1894661c6be/005.py  SHA256: 1e93734f4c94c26eb653e08128af741b104883e34dbfbb65085007228b2a6331
#!/usr/bin/env python3

from math import gcd
import secrets
import time

# ============================================================
# secp256k1
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

LOW  = 1 << 139
HIGH = 1 << 140

EXPONENTS = range(7, 13)


# ============================================================
# ECC
# ============================================================

INF = None


def inv_p(x):
    return pow(x, P - 2, P)


def point_add(A, B):

    if A is None:
        return B

    if B is None:
        return A

    x1, y1 = A
    x2, y2 = B

    if x1 == x2:

        if (y1 + y2) % P == 0:
            return None

        lam = (
            3 * x1 * x1 *
            inv_p(2 * y1)
        ) % P

    else:

        lam = (
            (y2 - y1) *
            inv_p(x2 - x1)
        ) % P

    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P

    return x3, y3


def scalar_mult(k):

    R = None
    Q = G

    while k:

        if k & 1:
            R = point_add(R, Q)

        Q = point_add(Q, Q)

        k >>= 1

    return R


def compressed(point):

    if point is None:
        return None

    x, y = point

    prefix = "02" if y % 2 == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# Modular-power generation
# ============================================================

def modular_candidate(R, e):

    return pow(R, e, N)


def in_puzzle_140(k):

    return LOW <= k < HIGH


# ============================================================
# Deterministic R candidates
# ============================================================

def structured_R_values():

    seen = set()

    def emit(x):

        x %= N

        if x == 0:
            return

        if x not in seen:

            seen.add(x)
            yield x

    # --------------------------------------------------------
    # Around powers of two
    # --------------------------------------------------------

    for b in range(1, 257):

        base = 1 << min(b, 255)

        for delta in range(-64, 65):

            x = base + delta

            if x > 0:

                yield from emit(x)

    # --------------------------------------------------------
    # Around the #140 boundaries
    # --------------------------------------------------------

    for b in range(128, 141):

        base = 1 << b

        for delta in range(-100000, 100001, 1000):

            x = base + delta

            if x > 0:

                yield from emit(x)

    # --------------------------------------------------------
    # Repeating-byte patterns
    # --------------------------------------------------------

    patterns = [
        0x00,
        0x01,
        0x11,
        0x22,
        0x33,
        0x55,
        0xAA,
        0xCC,
        0xFF,
    ]

    for byte in patterns:

        x = 0

        for _ in range(32):
            x = (x << 8) | byte

        yield from emit(x)

    # --------------------------------------------------------
    # Low-Hamming-weight values
    # --------------------------------------------------------

    for i in range(256):

        yield from emit(1 << i)

        for j in range(i + 1, min(i + 9, 256)):

            yield from emit(
                (1 << i) | (1 << j)
            )


# ============================================================
# Random R candidates
# ============================================================

def random_R_values(count):

    for _ in range(count):

        yield secrets.randbelow(N - 1) + 1


# ============================================================
# Search
# ============================================================

def search(random_count=100000):

    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("MODULAR POWER HYPOTHESIS SEARCH")
    print("=" * 72)

    print()
    print("Target:")
    print(TARGET)

    print()
    print("Interval:")
    print("2^139 <= k < 2^140")

    print()

    total_R = 0
    interval_hits = 0
    ecc_tests = 0

    start = time.time()

    # --------------------------------------------------------
    # Deterministic candidates
    # --------------------------------------------------------

    R_stream = structured_R_values()

    for R in R_stream:

        total_R += 1

        for e in EXPONENTS:

            k = modular_candidate(R, e)

            if not in_puzzle_140(k):
                continue

            interval_hits += 1

            print()
            print("=" * 72)
            print("INTERVAL HIT")
            print("=" * 72)

            print(f"e = {e}")
            print(f"R = 0x{R:064x}")
            print(f"k = 0x{k:064x}")

            print()
            print("Testing k*G ...")

            ecc_tests += 1

            pub = compressed(
                scalar_mult(k)
            )

            print()
            print("Generated:")
            print(pub)

            if pub.lower() == TARGET.lower():

                print()
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print("!!! SOLUTION FOUND !!!")
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print()
                print(f"e = {e}")
                print(f"R = 0x{R:064x}")
                print(f"k = 0x{k:064x}")

                return True

    # --------------------------------------------------------
    # Random phase
    # --------------------------------------------------------

    print()
    print("=" * 72)
    print("RANDOM MODULAR SEARCH")
    print("=" * 72)

    for R in random_R_values(random_count):

        total_R += 1

        for e in EXPONENTS:

            k = modular_candidate(R, e)

            if not in_puzzle_140(k):
                continue

            interval_hits += 1

            print()
            print("RANDOM INTERVAL HIT")
            print(f"e = {e}")
            print(f"R = 0x{R:064x}")
            print(f"k = 0x{k:064x}")

            ecc_tests += 1

            pub = compressed(
                scalar_mult(k)
            )

            print("Pub:", pub)

            if pub.lower() == TARGET.lower():

                print()
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print("!!! SOLUTION FOUND !!!")
                print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
                print()
                print(f"e = {e}")
                print(f"R = 0x{R:064x}")
                print(f"k = 0x{k:064x}")

                return True

    elapsed = time.time() - start

    print()
    print("=" * 72)
    print("SEARCH COMPLETE")
    print("=" * 72)

    print(f"R values tested:      {total_R:,}")
    print(f"Interval hits:        {interval_hits:,}")
    print(f"ECC verifications:    {ecc_tests:,}")
    print(f"Elapsed seconds:      {elapsed:.2f}")

    print()
    print("NO SOLUTION FOUND IN THIS CANDIDATE SET.")

    return False


if __name__ == "__main__":
    search(
        random_count=100000
    )
