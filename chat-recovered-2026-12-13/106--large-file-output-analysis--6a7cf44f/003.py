# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Large File Output Analysis
# Conversation ID: 6a7cf44f-fcc8-83e8-88dc-190ecc5b631d
# Created: 2026-08-12T22:31:49.097390+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2112--large-file-output-analysis--6a7cf44f-fcc8-83e8-88dc-190ecc5b631d/006.py  SHA256: c7af769bbaeefd6815ca8389c16cf7eb2aaea188e1227c3365d274d043cc1d9d
#!/usr/bin/env python3
"""
BITCOIN PUZZLE #140
COMPLETE INTEGER-POWER HYPOTHESIS SEARCH

Tests:

    k = R^e

for every integer exponent e for which an integer R >= 2
can produce a scalar in:

    2^139 <= k < 2^140

Then verifies every generated candidate against the target
secp256k1 compressed public key.

No external packages required.
"""

import time
import math

# ============================================================
# SECP256K1
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

LOW = 1 << 139
HIGH = 1 << 140


# ============================================================
# INTEGER ROOT
# ============================================================

def integer_nth_root(n, e):
    """
    Largest integer r such that r^e <= n.
    """

    if e == 1:
        return n

    # Initial approximation
    bits = n.bit_length()
    r = 1 << ((bits + e - 1) // e)

    # Newton iteration
    while True:
        r_next = (
            ((e - 1) * r)
            + n // pow(r, e - 1)
        ) // e

        if r_next >= r:
            break

        r = r_next

    while pow(r + 1, e) <= n:
        r += 1

    while pow(r, e) > n:
        r -= 1

    return r


# ============================================================
# JACOBIAN ECC
# ============================================================

def jacobian_double(Q):

    if Q is None:
        return None

    X1, Y1, Z1 = Q

    if Y1 == 0:
        return None

    S = (4 * X1 * Y1 * Y1) % P

    M = (3 * X1 * X1) % P

    X3 = (M * M - 2 * S) % P

    Y1sq = (Y1 * Y1) % P

    Y3 = (
        M * (S - X3)
        - 8 * Y1sq * Y1sq
    ) % P

    Z3 = (2 * Y1 * Z1) % P

    return X3, Y3, Z3


def jacobian_add(P1, P2):

    if P1 is None:
        return P2

    if P2 is None:
        return P1

    X1, Y1, Z1 = P1
    X2, Y2, Z2 = P2

    Z1Z1 = (Z1 * Z1) % P
    Z2Z2 = (Z2 * Z2) % P

    U1 = (X1 * Z2Z2) % P
    U2 = (X2 * Z1Z1) % P

    Z1Z1Z1 = (Z1Z1 * Z1) % P
    Z2Z2Z2 = (Z2Z2 * Z2) % P

    S1 = (Y1 * Z2Z2Z2) % P
    S2 = (Y2 * Z1Z1Z1) % P

    H = (U2 - U1) % P
    R = (S2 - S1) % P

    if H == 0:

        if R == 0:
            return jacobian_double(P1)

        return None

    HH = (H * H) % P
    HHH = (HH * H) % P

    V = (U1 * HH) % P

    X3 = (
        R * R
        - HHH
        - 2 * V
    ) % P

    Y3 = (
        R * (V - X3)
        - S1 * HHH
    ) % P

    Z3 = (
        H * Z1 * Z2
    ) % P

    return X3, Y3, Z3


def scalar_mult(k):

    result = None
    addend = (GX, GY, 1)

    while k:

        if k & 1:
            result = jacobian_add(result, addend)

        addend = jacobian_double(addend)

        k >>= 1

    return result


# ============================================================
# AFFINE CONVERSION
# ============================================================

def jacobian_to_affine(Q):

    if Q is None:
        return None

    X, Y, Z = Q

    zinv = pow(Z, P - 2, P)

    zinv2 = (zinv * zinv) % P

    zinv3 = (zinv2 * zinv) % P

    x = (X * zinv2) % P

    y = (Y * zinv3) % P

    return x, y


# ============================================================
# COMPRESSED PUBLIC KEY
# ============================================================

def compressed_pubkey(Q):

    x, y = jacobian_to_affine(Q)

    prefix = "02" if (y & 1) == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# FIND ALL INTEGER POWERS
# ============================================================

def generate_candidates():

    candidates = []

    # e=1 is simply every integer in the interval and is
    # obviously infeasible, so begin at e=2.
    #
    # For R >= 2:
    #
    # 2^e <= R^e
    #
    # Therefore e <= 139.

    print()
    print("=" * 72)
    print("INTEGER-POWER SEARCH SPACE")
    print("=" * 72)

    total = 0

    for e in range(2, 140):

        # Smallest R whose power can reach LOW
        r_min = integer_nth_root(LOW - 1, e) + 1

        # Largest R satisfying R^e < HIGH
        r_max = integer_nth_root(HIGH - 1, e)

        if r_min < 2:
            r_min = 2

        if r_min > r_max:
            continue

        count = r_max - r_min + 1

        print(
            f"e={e:3d} "
            f"R={r_min}..{r_max} "
            f"count={count:,}"
        )

        for R in range(r_min, r_max + 1):

            k = pow(R, e)

            if LOW <= k < HIGH:

                candidates.append(
                    (
                        e,
                        R,
                        k
                    )
                )

                total += 1

    print()
    print("-" * 72)
    print(f"TOTAL INTEGER-POWER CANDIDATES: {total:,}")
    print("-" * 72)

    return candidates


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("COMPLETE INTEGER-POWER HYPOTHESIS")
    print("=" * 72)

    print()
    print(f"LOW :  0x{LOW:064x}")
    print(f"HIGH:  0x{HIGH:064x}")

    candidates = generate_candidates()

    # --------------------------------------------------------
    # SAVE CANDIDATES
    # --------------------------------------------------------

    filename = "puzzle140_ALL_power_candidates.txt"

    print()
    print("Writing candidate file:")

    with open(filename, "w") as f:

        f.write("# Bitcoin Puzzle #140\n")
        f.write("# Complete integer-power hypothesis\n")
        f.write("# k = R^e\n")
        f.write("# Interval: 2^139 <= k < 2^140\n")
        f.write("#\n")

        for e, R, k in candidates:

            f.write(
                f"e={e} "
                f"R={R} "
                f"R_hex=0x{R:x} "
                f"k=0x{k:064x}\n"
            )

    print(f"Saved: {filename}")

    # --------------------------------------------------------
    # VERIFY
    # --------------------------------------------------------

    print()
    print("=" * 72)
    print("SECP256K1 VERIFICATION")
    print("=" * 72)

    start = time.time()

    total = len(candidates)

    for index, (e, R, k) in enumerate(candidates, 1):

        Q = scalar_mult(k)

        if Q is not None:

            pubkey = compressed_pubkey(Q)

            if pubkey == TARGET:

                elapsed = time.time() - start

                print()
                print("=" * 72)
                print("!!! MATCH FOUND !!!")
                print("=" * 72)

                print()
                print(f"e       = {e}")
                print(f"R       = {R}")
                print(f"R_hex   = 0x{R:x}")

                print()
                print(f"k       = {k}")
                print(f"k_hex   = 0x{k:064x}")

                print()
                print("Public key:")
                print(pubkey)

                print()
                print("Target:")
                print(TARGET)

                print()
                print(f"Elapsed: {elapsed:.2f} seconds")

                with open("puzzle140_MATCH.txt", "w") as f:

                    f.write("BITCOIN PUZZLE #140 MATCH\n")
                    f.write("=" * 60 + "\n")
                    f.write(f"e={e}\n")
                    f.write(f"R={R}\n")
                    f.write(f"R_hex=0x{R:x}\n")
                    f.write(f"k={k}\n")
                    f.write(f"k_hex=0x{k:064x}\n")
                    f.write(f"compressed_pubkey={pubkey}\n")
                    f.write(f"target={TARGET}\n")

                return

        if index % 1000 == 0:

            elapsed = time.time() - start

            rate = index / elapsed if elapsed else 0

            remaining = total - index

            eta = remaining / rate if rate else 0

            print(
                f"\r"
                f"{index:,}/{total:,} "
                f"{index * 100 / total:6.2f}% "
                f"{rate:8.1f} keys/sec "
                f"ETA {eta / 60:6.1f} min",
                end="",
                flush=True
            )

    elapsed = time.time() - start

    print()
    print()
    print("=" * 72)
    print("NO MATCH")
    print("=" * 72)

    print()
    print(f"Candidates tested : {total:,}")
    print(f"Elapsed           : {elapsed:.2f} sec")

    if elapsed:
        print(
            f"Average rate      : "
            f"{total / elapsed:.2f} keys/sec"
        )

    print()
    print("The complete integer-power hypothesis")
    print("for e=2 through e=139 produced no match.")


if __name__ == "__main__":
    main()
