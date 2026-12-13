# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Mathematical Bug and Search
# Conversation ID: 6a7c8434-a018-83e8-9d1f-38a681762737
# Created: 2026-08-12T14:33:25.679818+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; secp256k1 arithmetic
# Export path: scripts/2104--mathematical-bug-and-search--6a7c8434-a018-83e8-9d1f-38a681762737/023.py  SHA256: 6beb0339e191b189a2d4c14a9e7f6a7eef087b0c3256872688e4fa6e094a1637
#!/usr/bin/env python3

import hashlib


# ============================================================
# secp256k1
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)


# ============================================================
# Basic integer utilities
# ============================================================

def integer_cube_root(n: int) -> int:
    """Return floor(cuberoot(n)) exactly."""

    if n < 0:
        raise ValueError("negative input")

    if n < 2:
        return n

    lo = 0
    hi = 1 << ((n.bit_length() + 2) // 3)

    while lo + 1 < hi:
        mid = (lo + hi) // 2

        if mid * mid * mid <= n:
            lo = mid
        else:
            hi = mid

    return lo


def int_to_32bytes(x: int) -> bytes:
    """Encode integer as exactly 32 big-endian bytes."""

    if x < 0 or x >= 1 << 256:
        raise ValueError("integer does not fit in 32 bytes")

    return x.to_bytes(32, "big")


# ============================================================
# C-Theory decomposition
# ============================================================

def decompose(k: int):

    # Level 1
    r1 = integer_cube_root(k)

    rem = k - r1**3

    c1 = rem // (r1 * r1)
    d1 = rem - c1 * r1 * r1

    # Level 2
    r2 = integer_cube_root(r1)

    rem2 = r1 - r2**3

    c2 = rem2 // (r2 * r2)
    d2 = rem2 - c2 * r2 * r2

    return r1, c1, d1, r2, c2, d2


# ============================================================
# secp256k1 point arithmetic
# ============================================================

def inverse_mod(a: int, m: int) -> int:
    return pow(a, -1, m)


def point_add(P1, P2):

    if P1 is None:
        return P2

    if P2 is None:
        return P1

    x1, y1 = P1
    x2, y2 = P2

    # P + (-P) = infinity
    if x1 == x2 and (y1 + y2) % P == 0:
        return None

    # Point doubling
    if P1 == P2:

        # Tangent is vertical
        if y1 % P == 0:
            return None

        lam = (
            (3 * x1 * x1)
            * inverse_mod(2 * y1, P)
        ) % P

    # Ordinary addition
    else:

        lam = (
            (y2 - y1)
            * inverse_mod((x2 - x1) % P, P)
        ) % P

    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P

    return x3, y3


def scalar_mult(k: int, point=G):

    if k == 0:
        return None

    k %= N

    result = None
    addend = point

    while k:

        if k & 1:
            result = point_add(result, addend)

        addend = point_add(addend, addend)

        k >>= 1

    return result


# ============================================================
# Bitcoin Base58
# ============================================================

BASE58_ALPHABET = (
    "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
)


def base58_encode(data: bytes) -> str:

    num = int.from_bytes(data, "big")

    result = ""

    while num:
        num, rem = divmod(num, 58)
        result = BASE58_ALPHABET[rem] + result

    leading_zeroes = len(data) - len(data.lstrip(b"\x00"))

    return "1" * leading_zeroes + result


# ============================================================
# Bitcoin compressed public key
# ============================================================

def pubkey_from_private(k: int) -> bytes:

    if not 1 <= k < N:
        raise ValueError("invalid secp256k1 private scalar")

    point = scalar_mult(k)

    if point is None:
        raise ValueError("point at infinity")

    x, y = point

    prefix = b"\x02" if y % 2 == 0 else b"\x03"

    return prefix + x.to_bytes(32, "big")


# ============================================================
# Bitcoin P2PKH address
# ============================================================

def p2pkh_from_private(k: int) -> str:

    pubkey = pubkey_from_private(k)

    sha = hashlib.sha256(pubkey).digest()

    ripe = hashlib.new(
        "ripemd160",
        sha
    ).digest()

    # Mainnet P2PKH version byte
    payload = b"\x00" + ripe

    checksum = hashlib.sha256(
        hashlib.sha256(payload).digest()
    ).digest()[:4]

    return base58_encode(payload + checksum)


# ============================================================
# Puzzle data
# ============================================================

PUZZLES = {

    136: {
        "R": 35455,
        "target": "1UDHPdovvR985NrWSkdWQDEQ1xuRiTALq",
    },

    140: {
        "R": 46391,
        "target": "1QKBaU6WAeycb3DbKbLBkX7vJiaS8r42Xo",
    },

}


# ============================================================
# Candidate transformations
# ============================================================

def candidate_transformations(R: int):

    candidates = {}

    # --------------------------------------------------------
    # Pure powers
    # --------------------------------------------------------

    for exponent in range(1, 10):

        candidates[f"R^{exponent}"] = R ** exponent

    # --------------------------------------------------------
    # Modular powers
    # --------------------------------------------------------

    for exponent in range(1, 10):

        candidates[f"R^{exponent} mod N"] = (
            pow(R, exponent, N)
        )

    # --------------------------------------------------------
    # Simple arithmetic
    # --------------------------------------------------------

    candidates["R + 1"] = R + 1
    candidates["R - 1"] = R - 1

    candidates["R * 2"] = R * 2
    candidates["R * 3"] = R * 3
    candidates["R * 9"] = R * 9

    candidates["R^9 + 1"] = R**9 + 1
    candidates["R^9 - 1"] = R**9 - 1

    candidates["R^9 mod N"] = pow(R, 9, N)

    # --------------------------------------------------------
    # SHA256(R)
    # --------------------------------------------------------

    b = int_to_32bytes(R)

    sha = hashlib.sha256(b).digest()

    sha_int = int.from_bytes(sha, "big")

    candidates["SHA256(R)"] = sha_int
    candidates["SHA256(R) mod N"] = sha_int % N

    # --------------------------------------------------------
    # Double SHA256(R)
    # --------------------------------------------------------

    dsha = hashlib.sha256(sha).digest()

    dsha_int = int.from_bytes(dsha, "big")

    candidates["double-SHA256(R)"] = dsha_int
    candidates["double-SHA256(R) mod N"] = dsha_int % N

    # --------------------------------------------------------
    # Little endian
    # --------------------------------------------------------

    little = int.from_bytes(b, "little")

    candidates["little-endian(R)"] = little
    candidates["little-endian(R) mod N"] = little % N

    # --------------------------------------------------------
    # Byte reversal
    # --------------------------------------------------------

    reversed_bytes = b[::-1]

    reversed_int = int.from_bytes(
        reversed_bytes,
        "big"
    )

    candidates["byte-reverse(R)"] = reversed_int
    candidates["byte-reverse(R) mod N"] = reversed_int % N

    # --------------------------------------------------------
    # SHA256(R^9)
    # --------------------------------------------------------

    r9 = R**9

    if r9 < 1 << 256:

        r9_bytes = int_to_32bytes(r9)

        r9_sha = hashlib.sha256(
            r9_bytes
        ).digest()

        r9_sha_int = int.from_bytes(
            r9_sha,
            "big"
        )

        candidates["SHA256(R^9)"] = r9_sha_int
        candidates["SHA256(R^9) mod N"] = r9_sha_int % N

        # ----------------------------------------------------
        # Double SHA256(R^9)
        # ----------------------------------------------------

        r9_dsha = hashlib.sha256(
            r9_sha
        ).digest()

        r9_dsha_int = int.from_bytes(
            r9_dsha,
            "big"
        )

        candidates["double-SHA256(R^9)"] = r9_dsha_int
        candidates["double-SHA256(R^9) mod N"] = r9_dsha_int % N

    return candidates


# ============================================================
# Scalar validation
# ============================================================

def valid_scalar(k: int) -> bool:
    return 1 <= k < N


# ============================================================
# Test one puzzle
# ============================================================

def test_puzzle(
    puzzle_number: int,
    R: int,
    target: str
):

    print()
    print("=" * 80)
    print(f"PUZZLE #{puzzle_number}")
    print("=" * 80)

    print(f"R       = {R}")
    print(f"R^9     = {R**9}")
    print(f"Target  = {target}")
    print()

    candidates = candidate_transformations(R)

    matches = []

    valid_count = 0

    for name, k in candidates.items():

        if not valid_scalar(k):
            continue

        valid_count += 1

        try:
            address = p2pkh_from_private(k)

        except Exception:
            continue

        if address == target:

            matches.append(
                (name, k, address)
            )

            print()
            print("!!! MATCH !!!")
            print("Transformation:", name)
            print("Private scalar:", k)
            print("Address:", address)

    print()
    print(
        f"Valid scalar candidates tested: "
        f"{valid_count}"
    )

    if not matches:
        print(
            "No direct transformation matched "
            "this puzzle."
        )

    return matches


# ============================================================
# Main analysis
# ============================================================

def main():

    print()
    print("=" * 80)
    print("TWO-PUZZLE TRANSFORMATION ANALYSIS")
    print("=" * 80)

    # ========================================================
    # Verify decomposition
    # ========================================================

    print()
    print("=" * 80)
    print("DECOMPOSITION VERIFICATION")
    print("=" * 80)

    for number, data in PUZZLES.items():

        R = data["R"]

        k = R**9

        r1, c1, d1, r2, c2, d2 = (
            decompose(k)
        )

        reconstructed = (
            r1**3
            + c1 * r1**2
            + d1
        )

        print()
        print(f"Puzzle #{number}")
        print("-" * 40)

        print("k  =", k)

        print("R1 =", r1)
        print("C1 =", c1)
        print("D1 =", d1)

        print("R2 =", r2)
        print("C2 =", c2)
        print("D2 =", d2)

        print()
        print("Reconstructed =", reconstructed)
        print(
            "Exact match    =",
            reconstructed == k
        )

    # ========================================================
    # Address tests
    # ========================================================

    all_matches = {}

    for number, data in PUZZLES.items():

        matches = test_puzzle(
            number,
            data["R"],
            data["target"]
        )

        all_matches[number] = matches

    # ========================================================
    # Final summary
    # ========================================================

    print()
    print("=" * 80)
    print("FINAL SUMMARY")
    print("=" * 80)

    for number, matches in all_matches.items():

        if matches:

            print(
                f"#{number}: MATCH FOUND"
            )

            for name, k, address in matches:

                print("   ", name)
                print("      k       =", k)
                print("      address =", address)

        else:

            print(
                f"#{number}: no match"
            )

    # ========================================================
    # Cross-puzzle intersection
    # ========================================================

    names_136 = {
        m[0]
        for m in all_matches[136]
    }

    names_140 = {
        m[0]
        for m in all_matches[140]
    }

    common = names_136 & names_140

    print()
    print("=" * 80)
    print("COMMON TRANSFORMATIONS")
    print("=" * 80)

    if common:

        print(
            "Transformations matching BOTH puzzles:"
        )

        for name in sorted(common):
            print("   ", name)

    else:

        print(
            "No tested transformation matches "
            "both puzzles."
        )

    print()


# ============================================================
# Entry point
# ============================================================

if __name__ == "__main__":
    main()
