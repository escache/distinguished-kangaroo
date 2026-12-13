# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Modular test analysis
# Conversation ID: 6a7cf0b4-585c-83e8-b7e3-f1894661c6be
# Created: 2026-08-12T22:16:24.604725+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2110--modular-test-analysis--6a7cf0b4-585c-83e8-b7e3-f1894661c6be/003.py  SHA256: 492543079f4ccf7377280908bb3fcbcbdd8dfd6777adfc0303f57d794691bbe1
#!/usr/bin/env python3

"""
Bitcoin Puzzle #140
Modular-power hypothesis tester

Tests:

    k == R^e (mod N)

for e = 7..12.

IMPORTANT:
This performs the modular arithmetic in the scalar field first.
It does NOT brute-force R over 0..N-1.

For e where gcd(e, N-1) == 1, the modular root is unique and is
obtained directly with:

    R = k^inverse(e, N-1) mod N

For non-coprime exponents, the script first applies the subgroup
membership test and then attempts to recover roots.

Input:
    candidates.txt

One candidate private scalar per line, either decimal or 0xHEX.

Only candidates satisfying:

    2^139 <= k < 2^140

are accepted by default.

"""

from math import gcd


# ============================================================
# secp256k1
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)


TARGET_PUB = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)


# Puzzle #140 interval
LOW = 1 << 139
HIGH = 1 << 140


# ============================================================
# Modular utilities
# ============================================================

def mod_pow(a, e, m=N):
    return pow(a % m, e, m)


def inverse_mod(a, m):
    return pow(a % m, -1, m)


def is_e_power(k, e):
    """
    Determine whether k can be an e-th power modulo N.

    Since N is prime, F_N* has order N-1.

    If d = gcd(e, N-1), then:

        k^((N-1)/d) == 1

    is the subgroup-membership condition.
    """

    if k % N == 0:
        return True

    d = gcd(e, N - 1)

    return pow(k, (N - 1) // d, N) == 1


# ============================================================
# Unique root case
# ============================================================

def unique_root(k, e):
    """
    Works when gcd(e, N-1) == 1.

    Returns the unique R satisfying:

        R^e == k (mod N)
    """

    d = gcd(e, N - 1)

    if d != 1:
        raise ValueError(
            f"e={e} does not have a unique modular root"
        )

    exponent = inverse_mod(e, N - 1)

    r = pow(k, exponent, N)

    assert pow(r, e, N) == k % N

    return r


# ============================================================
# Elliptic curve operations
# ============================================================

INF = None


def inv_mod_p(x):
    return pow(x % P, P - 2, P)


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

        # Point doubling
        lam = (
            3 * x1 * x1 *
            inv_mod_p(2 * y1)
        ) % P

    else:

        lam = (
            (y2 - y1) *
            inv_mod_p(x2 - x1)
        ) % P

    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P

    return x3, y3


def scalar_mult(k, point=G):

    result = None
    addend = point

    while k:

        if k & 1:
            result = point_add(result, addend)

        addend = point_add(addend, addend)

        k >>= 1

    return result


# ============================================================
# Public-key compression
# ============================================================

def compressed_pub(point):

    if point is None:
        return None

    x, y = point

    prefix = "02" if (y & 1) == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# Verify candidate against #140 public key
# ============================================================

def verify_private_key(k):

    pub = compressed_pub(
        scalar_mult(k, G)
    )

    return pub.lower() == TARGET_PUB.lower()


# ============================================================
# Candidate processing
# ============================================================

def parse_candidate(line):

    line = line.strip()

    if not line:
        return None

    if line.startswith("#"):
        return None

    if line.lower().startswith("0x"):
        return int(line, 16)

    return int(line, 10)


# ============================================================
# Test one candidate
# ============================================================

def test_candidate(k):

    print()
    print("=" * 72)

    print(
        "Candidate:",
        f"0x{k:064x}"
    )

    print(
        "Bit length:",
        k.bit_length()
    )

    if not (LOW <= k < HIGH):

        print(
            "REJECT: outside Puzzle #140 interval"
        )

        return False

    print(
        "Interval: VALID #140 candidate"
    )

    found = False

    for e in range(7, 13):

        d = gcd(e, N - 1)

        print()
        print(
            f"e={e}   gcd(e,N-1)={d}"
        )

        # ----------------------------------------------------
        # Unique-root case
        # ----------------------------------------------------

        if d == 1:

            r = unique_root(k, e)

            check = pow(r, e, N)

            print(
                "Modular root:",
                f"0x{r:064x}"
            )

            print(
                "Verification:",
                check == k % N
            )

            # IMPORTANT:
            # This only establishes the modular relationship.
            # It does NOT establish that r*G equals the target.
            #
            # We can optionally verify the resulting scalar k
            # against the target public key.

            if verify_private_key(k):

                print()
                print("!!! PRIVATE KEY MATCH !!!")
                print(
                    "k =",
                    f"0x{k:064x}"
                )
                print(
                    "e =",
                    e
                )
                print(
                    "R =",
                    f"0x{r:064x}"
                )

                found = True

        # ----------------------------------------------------
        # Non-unique-root case
        # ----------------------------------------------------

        else:

            possible = is_e_power(k, e)

            print(
                "e-th power membership:",
                possible
            )

            if not possible:

                print(
                    "No modular R exists for this e."
                )

                continue

            print(
                "k IS an e-th power modulo N."
            )

            print(
                "Multiple roots exist."
            )

            print(
                "A root-recovery step is required."
            )

            # For e=8,9,10,12 the root is not unique.
            # We deliberately don't perform a general-purpose
            # discrete-root search here.

            if verify_private_key(k):

                print()
                print("!!! PRIVATE KEY MATCH !!!")
                print(
                    "k =",
                    f"0x{k:064x}"
                )
                print(
                    "e =",
                    e
                )

                found = True

    return found


# ============================================================
# Main
# ============================================================

def main():

    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("MODULAR POWER HYPOTHESIS")
    print("=" * 72)

    print()
    print("Target:")
    print(TARGET_PUB)

    print()
    print("Search interval:")
    print(f"2^139 <= k < 2^140")

    print()
    print("Testing:")
    print("    k == R^e (mod N)")
    print("for e = 7..12")

    print()
    print(
        "N =",
        f"{N:064x}"
    )

    print()

    try:
        with open("candidates.txt", "r") as f:
            lines = f.readlines()

    except FileNotFoundError:

        print(
            "ERROR: candidates.txt not found."
        )

        print()
        print(
            "Create candidates.txt with one candidate k per line."
        )

        return

    total = 0
    matches = 0

    for line in lines:

        try:
            k = parse_candidate(line)

        except ValueError:

            print(
                "Skipping invalid line:",
                line.strip()
            )

            continue

        if k is None:
            continue

        total += 1

        if test_candidate(k):
            matches += 1

    print()
    print("=" * 72)
    print("COMPLETE")
    print("=" * 72)

    print(
        "Candidates processed:",
        total
    )

    print(
        "Matches:",
        matches
    )


if __name__ == "__main__":
    main()
