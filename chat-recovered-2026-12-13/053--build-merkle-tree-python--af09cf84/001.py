# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Build Merkle Tree Python
# Conversation ID: af09cf84-37e1-40ee-86b9-0fad10e446bf
# Created: 2024-07-13T04:07:25.336091+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1515--build-merkle-tree-python--af09cf84-37e1-40ee-86b9-0fad10e446bf/001.py  SHA256: 052d921ead8315935d38b5c36b6312b9afbccb18aefe90929728ca1ba95171e0
import hashlib

# Example keys in hexadecimal format
keys_hex = [
    "0000000000000000000000000000000000000000000000000000000000000001",
    "0000000000000000000000000000000000000000000000000000000000000003",
    "0000000000000000000000000000000000000000000000000000000000000007",
    # Add all your keys here
]

# Convert keys from hexadecimal to bytes
keys_bytes = [bytes.fromhex(key) for key in keys_hex]

# Function to hash bytes using SHA-256
def sha256(data):
    return hashlib.sha256(data).digest()

# Function to build Merkle tree
def build_merkle_tree(data):
    if len(data) == 0:
        return None
    if len(data) == 1:
        return data[0]

    # Recursive pair and hash
    pairs = []
    for i in range(0, len(data), 2):
        if i + 1 < len(data):
            pairs.append(sha256(data[i] + data[i + 1]))
        else:
            pairs.append(sha256(data[i] + data[i]))

    return build_merkle_tree(pairs)

# Convert keys to hashed bytes
hashed_keys = [sha256(key) for key in keys_bytes]

# Build Merkle tree
merkle_root = build_merkle_tree(hashed_keys)

print("Merkle Root:", merkle_root.hex())
