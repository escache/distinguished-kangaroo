# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/015.py  SHA256: 7d9b0024dd9c85707fb1884febff17f381b563f1599e666708d3d0495e479b03
def verify_candidate(seed, max_index=65):
    """
    Verify that the candidate seed, when used to generate chain elements from 1 to max_index,
    produces the expected significant values.
    
    The function iterates through each index from 1 to max_index:
      - It computes the next chain element using chain_next_value.
      - It checks whether the computed "significant" portion matches the expected value.
      
    If any index does not match, the candidate seed is rejected.
    """
    current_value = seed
    for n in range(1, max_index + 1):
        current_value, S, L = chain_next_value(current_value, n)
        S_hex = format(S, 'x').zfill(L)
        expected = expected_significant.get(n)
        print(f"Index {n}: computed significant = {S_hex} (expected: {expected})")
        if expected is None or S_hex.lower() != expected.lower():
            print(f"Seed {seed} rejected at index {n}.")
            return False
    return True

if __name__ == '__main__':
    # In search mode, after candidate_seed_search returns candidate seeds:
    if sys.argv[1].lower() == "search":
        if len(sys.argv) != 6:
            print("Usage: python combined_chain_search.py search <n> <expected_sig> <candidate_min> <candidate_max>")
            sys.exit(1)
        try:
            n = int(sys.argv[2])
            expected_sig = sys.argv[3]
            candidate_min = int(sys.argv[4])
            candidate_max = int(sys.argv[5])
        except ValueError:
            print("Error: n, candidate_min, and candidate_max must be integers.")
            sys.exit(1)
        # First, search for candidate seeds at the specified index.
        candidates = candidate_seed_search(n, expected_sig, candidate_min, candidate_max)
        print("\nVerifying candidates for the complete chain (indices 1 to 65)...")
        for seed in candidates:
            if verify_candidate(seed, max_index=65):
                print(f"\nVerified master seed found: {seed}")
                print("Complete chain:")
                generate_chain(seed, 65)
                break
        else:
            print("\nNo candidate seed produced the complete chain of expected significant parts.")
