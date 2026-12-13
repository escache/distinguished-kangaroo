# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Endian conversion testing
# Conversation ID: 6a7e3722-b7d4-83e8-b798-2ffdb42084fa
# Created: 2026-08-13T21:29:12.754999+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2114--endian-conversion-testing--6a7e3722-b7d4-83e8-b798-2ffdb42084fa/061.py  SHA256: 3d3b2e2b2452c58cd9c5af6ce03200bfd90a925587a3b5623a08717fe1734151
print("\nLAG-1 STRUCTURAL TESTS")

tests = [
    ("same-bit n→n+1", 1, 0),
    ("diagonal +1/+1", 1, 1),
    ("diagonal +1/-1", 1, -1),
]

for name, dn, di in tests:
    flips, total = lag_flips(dn, di)
    rate = flips / total if total else 0
    z = (flips - total / 2) / math.sqrt(total / 4) if total else 0

    print(
        f"{name:20s} "
        f"flips={flips:6d} "
        f"total={total:6d} "
        f"agreement={1-rate:.6f} "
        f"flip_rate={rate:.6f} "
        f"z={z:+.3f}"
    )
