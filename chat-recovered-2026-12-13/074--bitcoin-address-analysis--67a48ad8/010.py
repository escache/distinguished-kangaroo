# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/013.py  SHA256: f76f03b7a34266d972cd1c26aaf3cb23d97eb511634d4f30e02d044f6fcb1ab1
def verify_candidate(seed, max_index=65):
    """
    Starting from the candidate seed, generate the chain incrementally.
    At each step, check that the significant part matches the expected value.
    If the first chain element does not produce "1", immediately return False.
    Only if every element from 1 to max_index matches, return True.
    """
    current_value = seed
    for n in range(1, max_index + 1):
        current_value, S, L = chain_next_value(current_value, n)
        S_hex = format(S, 'x').zfill(L)
        expected = expected_significant.get(n)
        # Print step-by-step information (optional)
        print(f"Index {n}: computed significant = {S_hex} (expected: {expected})")
        if expected is None or S_hex.lower() != expected.lower():
            # If any element fails to produce the expected significant part,
            # then reject this candidate.
            print(f"Seed {seed} failed at index {n}.")
            return False
    return True
