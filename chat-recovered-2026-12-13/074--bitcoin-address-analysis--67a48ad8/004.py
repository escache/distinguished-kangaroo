# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/004.py  SHA256: 28b7d2f0ec3ccbcaaac61cf83884fb310fef329ae9beb03b5bdef24e2d74b620
#!/usr/bin/env python3
import hashlib
import math
import sys

def int_to_bytes(i, length):
    """Convert an integer i to a byte string of the given length (big-endian)."""
    return i.to_bytes(length, byteorder='big')

def determine_L(n):
    """
    Determine the number of significant hex digits L for chain element n.
    Here we use the rule:
         L = ceil(n / 4)
    This rule reproduces the known lengths for n=1..65.
    """
    return math.ceil(n / 4)

def chain_next_value(prev_value, n):
    """
    Given the previous 256-bit integer `prev_value` and the chain index n,
    compute the next 256-bit integer Xₙ by hashing (prev_value || n).

    Then the "significant" part is defined as:
         Sₙ = Xₙ mod (16^L)
    where L = determine_L(n).
    Returns (X, S, L).
    """
    L = determine_L(n)
    m = 16 ** L

    # Concatenate the 32-byte previous value with 4 bytes representing n.
    input_bytes = prev_value.to_bytes(32, byteorder='big') + int_to_bytes(n, 4)
    
    # Compute the SHA-256 hash of the input.
    h_bytes = hashlib.sha256(input_bytes).digest()
    X = int.from_bytes(h_bytes, byteorder='big')  # a 256-bit integer
    
    # Compute the significant part: X mod (16^L)
    S = X % m
    return X, S, L

def format_256bit(X):
    """Return a 64-character hexadecimal string for a 256-bit integer X."""
    return format(X, '064x')

def candidate_seed_search(n, expected_sig, candidate_min, candidate_max):
    """
    Search for candidate seed values (treated as 256-bit integers) in the range
    [candidate_min, candidate_max] that produce the expected significant output
    when used as the seed for chain element n.
    
    Parameters:
      n: the chain index (integer)
      expected_sig: expected significant portion (hex string, e.g., "1" for n=1)
      candidate_min, candidate_max: integer range for candidate seed values
      
    Prints and returns any candidate seeds (and full hash values) that match.
    """
    results = []
    L = determine_L(n)
    m = 16 ** L
    print(f"Searching for index n = {n} with expected significant S = {expected_sig} (L = {L}, m = 16^{L} = {m})")
    
    for candidate in range(candidate_min, candidate_max + 1):
        # In our simplified model, assume the candidate seed is the entire 256-bit value,
        # meaning the unknown part is in the lower bits and the rest are fixed (zeros).
        seed = candidate  
        X, S, _ = chain_next_value(seed, n)
        # Format the significant portion as an L-digit hex string (leading zeros if needed)
        S_hex = format(S, 'x').zfill(L)
        if S_hex.lower() == expected_sig.lower():
            results.append((seed, X, S_hex))
            print(f"Candidate seed {seed} produces S: {S_hex} (full hash: {format_256bit(X)})")
    if not results:
        print("No candidate seed found in the given range.")
    return results

if __name__ == '__main__':
    # Usage: python candidate_seed.py <n> <expected_sig> <candidate_min> <candidate_max>
    if len(sys.argv) != 5:
        print("Usage: python candidate_seed.py <n> <expected_sig> <candidate_min> <candidate_max>")
        print("Example: python candidate_seed.py 1 1 0 65535")
        sys.exit(1)
    try:
        n = int(sys.argv[1])
        expected_sig = sys.argv[2]
        candidate_min = int(sys.argv[3])
        candidate_max = int(sys.argv[4])
    except ValueError:
        print("Error: n, candidate_min, and candidate_max must be integers.")
        sys.exit(1)
    
    candidate_seed_search(n, expected_sig, candidate_min, candidate_max)
