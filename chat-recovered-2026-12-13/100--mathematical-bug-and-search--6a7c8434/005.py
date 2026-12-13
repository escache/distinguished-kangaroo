# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Mathematical Bug and Search
# Conversation ID: 6a7c8434-a018-83e8-9d1f-38a681762737
# Created: 2026-08-12T14:33:25.679818+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; secp256k1 arithmetic
# Export path: scripts/2104--mathematical-bug-and-search--6a7c8434-a018-83e8-9d1f-38a681762737/064.py  SHA256: 14820acd29129a19a2a18d5d2c0af476ae28f14186f62e8f404118a3b651d265
for number, data in PUZZLES.items():

    R = data["R"]
    target = data["target"]

    k = R ** 9

    compressed = p2pkh_from_private(k)
    uncompressed = p2pkh_from_private_uncompressed(k)

    print()
    print("=" * 80)
    print(f"PUZZLE #{number}")
    print("=" * 80)

    print("R =", R)
    print("k =", k)

    print()
    print("Target:")
    print(target)

    print()
    print("Compressed:")
    print(compressed)
    print("MATCH:", compressed == target)

    print()
    print("Uncompressed:")
    print(uncompressed)
    print("MATCH:", uncompressed == target)
