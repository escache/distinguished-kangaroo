# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Endian conversion testing
# Conversation ID: 6a7e3722-b7d4-83e8-b798-2ffdb42084fa
# Created: 2026-08-13T21:29:12.754999+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2114--endian-conversion-testing--6a7e3722-b7d4-83e8-b798-2ffdb42084fa/069.py  SHA256: e9c9de4d1ea32f2210da6cbcbca2128b98e4160c16d3e2937b554e6f61b2c9b6
# n -> n+5, i -> i-5
for r in range(5):
    flips = total = 0

    for n in range(N - 5):
        a = M[n]
        b = M[n + 5]

        # i-5 must exist in destination
        for i in range(5, min(len(a), len(b) + 5)):
            if i % 5 != r:
                continue

            flips += a[i] ^ b[i - 5]
            total += 1

    agreement = 1 - flips / total
    z = (flips - total / 2) / math.sqrt(total / 4)

    print(
        f"class {r}: "
        f"flips={flips} "
        f"total={total} "
        f"agreement={agreement:.6%} "
        f"z={z:+.3f}"
    )
