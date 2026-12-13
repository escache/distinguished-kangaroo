# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Key Verification and Correction
# Conversation ID: 6a7c82ce-0ea8-83e8-adc4-f954e0f68864
# Created: 2026-08-12T14:27:26.904643+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; secp256k1 arithmetic
# Export path: scripts/2103--key-verification-and-correction--6a7c82ce-0ea8-83e8-adc4-f954e0f68864/008.py  SHA256: 63a78eabeb92222ddf92282376e243d0f7a11ba3802c02cd4637f9e37a461319
for label, k in [
    ("#136", 35455**9),
    ("#140", 46391**9),
]:
    print(label)
    print("k =", k)
    print("hex =", f"{k:064x}")
    print("bits =", k.bit_length())

    r1, c1, d1, r2, c2, d2 = decompose(k)

    print("R1 =", r1)
    print("C1 =", c1)
    print("D1 =", d1)
    print("R2 =", r2)
    print("C2 =", c2)
    print("D2 =", d2)

    reconstructed = (
        r1**3 +
        c1*r1**2 +
        d1
    )

    print("reconstructed =", reconstructed)
    print("matches =", reconstructed == k)
    print()
