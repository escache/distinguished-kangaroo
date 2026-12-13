# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Key Verification and Correction
# Conversation ID: 6a7c82ce-0ea8-83e8-adc4-f954e0f68864
# Created: 2026-08-12T14:27:26.904643+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; secp256k1 arithmetic
# Export path: scripts/2103--key-verification-and-correction--6a7c82ce-0ea8-83e8-adc4-f954e0f68864/007.py  SHA256: ecc927f73f8dc411a53b59548a61032479d4caf365acc0d2aeacb749d34b733a
def integer_cube_root(n: int) -> int:
    """Return floor(cuberoot(n)) exactly."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n

    # Initial upper bound: 2^ceil(bit_length/3)
    lo = 0
    hi = 1 << ((n.bit_length() + 2) // 3)

    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if mid * mid * mid <= n:
            lo = mid
        else:
            hi = mid

    return lo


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
