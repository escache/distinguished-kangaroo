# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Analysis
# Conversation ID: 67a48ad8-9a68-8004-b5ee-6a112392306a
# Created: 2025-02-06T10:11:36.851555+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1894--bitcoin-address-analysis--67a48ad8-9a68-8004-b5ee-6a112392306a/016.py  SHA256: 6888e4b3f1a090eab82b86dad1c2565b27d41a054d18797ebf9bebbacc1cf94d
#!/usr/bin/env python3
import hashlib
import math

def int_to_bytes(i, length):
    """Convert an integer i to a byte string of the given length (big-endian)."""
    return i.to_bytes(length, byteorder='big')

def determine_L(n):
    """
    Determine the number of significant hex digits L for chain element n.
    Here we use the rule: L = ceil(n / 4)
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
    input_bytes = prev_value.to_bytes(32, byteorder='big') + int_to_bytes(n, 4)
    h_bytes = hashlib.sha256(input_bytes).digest()
    X = int.from_bytes(h_bytes, byteorder='big')
    S = X % m
    return X, S, L

def format_256bit(X):
    """Return a 64-character hexadecimal string for a 256-bit integer X."""
    return format(X, '064x')

# Expected significant parts for indices 1 through 65.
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

def generate_chain(seed, chain_length):
    """
    Generate and print the chain of values starting from a given seed.
    """
    current_value = seed
    for n in range(1, chain_length + 1):
        current_value, S, L = chain_next_value(current_value, n)
        full_hex = format_256bit(current_value)
        significant_str = full_hex[-L:]
        print(f"Index {n:2d}: {full_hex[:-L]}[{significant_str}]   Expected: {expected_significant.get(n, 'N/A')}")
    return current_value

def verify_candidate(seed, max_index=65):
    """
    Verify candidate seed by iterating through each index from 1 to max_index.
    For each index, if the computed significant part does not match the expected value,
    log the failure and return False.
    If all indices match, return True.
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

def full_candidate_search(candidate_min, candidate_max, max_index=65):
    """
    Iterate through candidate seeds from candidate_min to candidate_max.
    For each candidate, generate the chain step by step.
    If the candidate seed produces the expected significant part at each index,
    log the successful chain. Otherwise, log the failure and move on.
    """
    for seed in range(candidate_min, candidate_max + 1):
        print(f"\nTrying candidate seed: {seed}")
        current_value = seed
        valid = True
        for n in range(1, max_index + 1):
            current_value, S, L = chain_next_value(current_value, n)
            S_hex = format(S, 'x').zfill(L)
            expected = expected_significant.get(n)
            if S_hex.lower() != expected.lower():
                print(f"  Failure at index {n}: computed {S_hex} (expected {expected})")
                valid = False
                break
            else:
                print(f"  Index {n}: computed {S_hex} matches expected {expected}")
        if valid:
            print(f"\nCandidate seed {seed} produced a complete chain matching expected values!")
            print("Complete chain:")
            generate_chain(seed, max_index)
            # Optionally, return or break if you want only the first success.
            return seed
    print("\nNo candidate seed in the range produced the complete chain.")
    return None

if __name__ == '__main__':
    # Remove command-line flags for this mode. Instead, define the candidate range here.
    # For example, candidate seeds from 0 to 65535.
    candidate_min = 0
    candidate_max = 65535
    max_index = 65  # Adjust if needed.
    print("Starting full candidate search...")
    verified_seed = full_candidate_search(candidate_min, candidate_max, max_index)
    if verified_seed is not None:
        print(f"\nVerified master seed found: {verified_seed}")
    else:
        print("\nNo valid seed found in the candidate range.")
