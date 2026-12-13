# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Build Merkle Tree Python
# Conversation ID: af09cf84-37e1-40ee-86b9-0fad10e446bf
# Created: 2024-07-13T04:07:25.336091+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1515--build-merkle-tree-python--af09cf84-37e1-40ee-86b9-0fad10e446bf/006.py  SHA256: a6a1f39aae2fda6e7c0bf24a00d22457e5aac89599389f699acaeb5abe389874
00000000000000000000000000000000000000000000000000001eb25c90795d61c",
    "00000000000000000000000000000000000000000000000000002c675b852189",
    "00000000000000000000000000000000000000000000000000007496cbb87cab",
    "000000000000000000000000000000000000000000000000000fc07a1825367b",
    "0000000000000000000000000000000000000000000000000013c96a3742f649",
]

# Convert keys from hexadecimal to bytes
keys_bytes = [bytes.fromhex(key) for key in keys_hex]

# Function to hash bytes using SHA-256
def sha256(data):
    return hashlib.sha256(data).digest()

# Compute hashes for all keys
hashed_keys = [sha256(key) for key in keys_bytes]

# Function to build Merkle tree
def build_merkle_tree(data):
    if len(data) == 0:
        return None
    if len(data) == 1:
        return data[0]

    # Initialize levels with leaf nodes (hashed keys)
    levels = [data]

    while len(levels[-1]) > 1:
        current_level = levels[-1]
        next_level = []

        # Pair and hash nodes at current level
        for i in range(0, len(current_level), 2):
            if i + 1 < len(current_level):
                combined_hash = sha256(current_level[i] + current_level[i + 1])
            else:
                combined_hash = sha256(current_level[i] + current_level[i])

            next_level.append(combined_hash)

        # Move to the next level
        levels.append(next_level)

    return levels

# Build Merkle tree
merkle_tree = build_merkle_tree(hashed_keys)

# Function to generate Merkle proof for a leaf node
def generate_merkle_proof(tree, index):
    proof = []
    current_index = index

    for level in tree:
        if current_index % 2 == 0 and current_index + 1 < len(level):
            sibling_index = current_index + 1
        elif current_index % 2 == 1 and current_index - 1 < len(level):
            sibling_index = current_index - 1
        else:
            sibling_index = -1

        if sibling_index != -1:
            proof.append(level[sibling_index])

        current_index //= 2

    return proof

# Function to verify Merkle proof
def verify_merkle_proof(root_hash, leaf_hash, index, proof):
    current_hash = leaf_hash

    for proof_hash in proof:
        if index % 2 == 0:
            current_hash = sha256(current_hash + proof_hash)
        else:
            current_hash = sha256(proof_hash + current_hash)

        index //= 2

    return current_hash == root_hash

# Example usage to verify a proof
leaf_index = 3  # Example index to verify
proof = generate_merkle_proof(merkle_tree, leaf_index)
verified = verify_merkle_proof(merkle_tree[-1][0], hashed_keys[leaf_index], leaf_index, proof)

print("Merkle Proof Verified:", verified)
print("Merkle Root:", merkle_tree[-1][0].hex())
