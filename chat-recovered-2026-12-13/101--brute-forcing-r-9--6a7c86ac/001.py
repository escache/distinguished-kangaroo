# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Brute-forcing R^9
# Conversation ID: 6a7c86ac-3ed4-83e8-ba7b-122c945321b1
# Created: 2026-08-12T14:43:57.418020+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2106--brute-forcing-r-9--6a7c86ac-3ed4-83e8-ba7b-122c945321b1/003.py  SHA256: 8fa5ac881025694a1766284a21b18b0a0214c8c54043eaf7ffad9db87de1650b
#!/usr/bin/env python3

# #140: test whether public key corresponds to k = R^9 mod n

import hashlib

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)

TARGET = bytes.fromhex(
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)


def inv(x):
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

        m = (3 * x1 * x1) * inv(2 * y1) % P
    else:
        m = (y2 - y1) * inv(x2 - x1) % P

    x3 = (m * m - x1 - x2) % P
    y3 = (m * (x1 - x3) - y1) % P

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


def compress(Q):
    x, y = Q
    prefix = b"\x02" if y % 2 == 0 else b"\x03"
    return prefix + x.to_bytes(32, "big")


def uncompress(Q):
    x, y = Q
    return (
        b"\x04"
        + x.to_bytes(32, "big")
        + y.to_bytes(32, "big")
    )


def test_R(R):
    # Proposed relationship:
    #
    #       k = R^9
    #
    # secp256k1 scalar arithmetic is modulo N.
    k = pow(R, 9, N)

    if k == 0:
        return None

    Q = scalar_mult(k)

    if Q is None:
        return None

    compressed = compress(Q)
    uncompressed = uncompress(Q)

    if compressed == TARGET:
        return "compressed", k, Q

    # TARGET is currently compressed, but retain this for completeness.
    if uncompressed == TARGET:
        return "uncompressed", k, Q

    return None


# ------------------------------------------------------------
# CONFIGURE SEARCH RANGE
# ------------------------------------------------------------

START = 1
END = 100_000


print("Target:")
print(TARGET.hex())
print()
print(f"Searching R = {START} ... {END - 1}")
print("Testing k = R^9 mod N")
print()

for R in range(START, END):

    result = test_R(R)

    if result:
        encoding, k, Q = result

        print("=" * 70)
        print("FOUND")
        print("=" * 70)
        print("R =", R)
        print("R^9 =", R ** 9)
        print("k mod N =", k)
        print("encoding =", encoding)
        print("public key =", TARGET.hex())
        print("point X =", hex(Q[0]))
        print("point Y =", hex(Q[1]))
        print("=" * 70)

        break

    if R % 1000 == 0:
        print(f"tested R <= {R}")

else:
    print()
    print("NO MATCH")
    print(f"No R in [{START}, {END}) satisfies Q = (R^9 mod N)G")
