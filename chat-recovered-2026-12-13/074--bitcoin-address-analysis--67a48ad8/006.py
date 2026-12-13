# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/006.py  SHA256: 039645d1e704a63953329c2bc5f2443de00f1b8e1c51b7b8eef4f5c75ceb9689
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

    # Prepare input: previous 256-bit value (32 bytes) concatenated with n (4 bytes).
    input_bytes = prev_value.to_bytes(32, byteorder='big') + int_to_bytes(n, 4)
    
    # Compute SHA-256 hash.
    h_bytes = hashlib.sha256(input_bytes).digest()
    X = int.from_bytes(h_bytes, byteorder='big')  # a 256-bit integer
    
    # The "significant" part is the remainder modulo m.
    S = X % m
    return X, S, L

def format_256bit(X):
    """Return a 64-character hexadecimal string for a 256-bit integer X."""
    return format(X, '064x')

# Expected significant parts for indices 1 through 65 (given in hexadecimal, without leading zeros).
expected_significant = {
    1: "1",
    2: "3",
    3: "7",
    4: "8",
    5: "15",
    6: "31",
    7: "4c",
    8: "e0",
    9: "1d3",
    10: "202",
    11: "483",
    12: "a7b",
    13: "1460",
    14: "2930",
    15: "68f3",
    16: "c936",
    17: "1764f",
    18: "3080d",
    19: "5749f",
    20: "d2c55",
    21: "1ba534",
    22: "2de40f",
    23: "556e52",
    24: "dc2a04",
    25: "1fa5ee5",
    26: "340326e",
    27: "6ac3875",
    28: "d916ce8",
    29: "17e2551e",
    30: "3d94cd64",
    31: "7d4fe747",
    32: "b862a62e",
    33: "1a96ca8d8",
    34: "34a65911d",
    35: "4aed21170",
    36: "9de820a7c",
    37: "1757756a93",
    38: "22382facd0",
    39: "4b5f8303e9",
    40: "e9ae4933d6",
    41: "153869acc5b",
    42: "2a221c58d8f",
    43: "6bd3b27c591",
    44: "e02b35a358f",
    45: "122fca143c05",
    46: "2ec18388d544",
    47: "6cd610b53cba",
    48: "ade6d7ce3b9b",
    49: "174176b015f4d",
    50: "22bd43c2e9354",
    51: "75070a1a009d4",
    52: "efae164cb9e3c",
    53: "180788e47e326c",
    54: "236fb6d5ad1f43",
    55: "6abe1f9b67e114",
    56: "9d18b63ac4ffdf",
    57: "1eb25c90795d61c",
    58: "2c675b852189a21",
    59: "7496cbb87cab44f",
    60: "fc07a1825367bbe",
    61: "13c96a3742f64906",
    62: "363d541eb611abee",
    63: "7cce5efdaccf6808",
    64: "f7051f27b09112d4",
    65: "1a838b13505b26867"
}

############################
# Candidate Seed Search Functionality
############################

def candidate_seed_search(n, expected_sig, candidate_min, candidate_max):
    """
    Search for candidate seed values (treated as 256-bit integers) in the range
    [candidate_min, candidate_max] that produce the expected significant output
    when used as the initial seed (X0) for chain element n.
    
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
        X_candidate, S_candidate, _ = chain_next_value(candidate, n)
        S_hex = format(S_candidate, 'x').zfill(L)
        if S_hex.lower() == expected_sig.lower():
            results.append((candidate, X_candidate, S_hex))
            print(f"Candidate seed {candidate} produces S: {S_hex} (full hash: {format_256bit(X_candidate)})")
    if not results:
        print("No candidate seed found in the given range.")
    return results

############################
# Chain Generation Functionality
############################

def generate_chain(seed, chain_length):
    """
    Generate and print a chain of values starting from the given seed.
    """
    current_value = seed
    for n in range(1, chain_length + 1):
        current_value, S, L = chain_next_value(current_value, n)
        full_hex = format_256bit(current_value)
        significant_str = full_hex[-L:]
        
        expected_note = ""
        if n in expected_significant:
            expected = expected_significant[n].lower()
            if significant_str.lower() == expected:
                expected_note = f"   (matches expected: {expected})"
            else:
                expected_note = f"   (*** expected {expected} ***)"
        print(f"Element {n:3d}: {full_hex[:-L]}[{significant_str}]{expected_note}")

############################
# Main functionality
############################

if __name__ == '__main__':
    # If no arguments are provided, run in chain mode.
    if len(sys.argv) == 1:
        print("Chain Mode: Generating chain from fixed seed.")
        seed_hex = "DEADBEEFCAFEBABE1234567890ABCDEFDEADBEEFCAFEBABE1234567890ABCDEF"
        seed = int(seed_hex, 16)
        chain_length = 65  # print first 65 elements
        generate_chain(seed, chain_length)
    else:
        # Search mode: Expected usage:
        #   python combined_chain_search.py search <n> <expected_sig> <candidate_min> <candidate_max>
        # This means sys.argv should have 6 elements: [script, "search", n, expected_sig, candidate_min, candidate_max]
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
            candidate_seed_search(n, expected_sig, candidate_min, candidate_max)
        else:
            print("Unknown mode. Use no arguments for chain mode or 'search' for candidate search.")
