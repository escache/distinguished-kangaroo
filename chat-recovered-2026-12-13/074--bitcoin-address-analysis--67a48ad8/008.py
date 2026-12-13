# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/011.py  SHA256: 041d4ddfba106b561a5bacb44ce217477112dd059558668195732dd9a78d6bac
def verify_candidate(seed, max_index=65):
    """
    Verify that the candidate seed, when used to generate chain elements from 1 to max_index,
    produces the expected significant values.
    
    In particular, if the first chain element does not produce "1" as its significant value,
    then the candidate is immediately rejected.
    """
    # Check index 1 first.
    _, S, L = chain_next_value(seed, 1)
    S_hex = format(S, 'x').zfill(L)
    expected_first = expected_significant.get(1)
    if S_hex.lower() != expected_first.lower():
        # Reject immediately if the first chain element is not as expected.
        return False
    
    # If the first element matches, then check the rest from index 2 to max_index.
    for n in range(2, max_index + 1):
        _, S, L = chain_next_value(seed, n)
        S_hex = format(S, 'x').zfill(L)
        expected = expected_significant.get(n)
        if expected is None or S_hex.lower() != expected.lower():
            return False
    return True
