# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Build Merkle Tree Python
# Conversation ID: af09cf84-37e1-40ee-86b9-0fad10e446bf
# Created: 2024-07-13T04:07:25.336091+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1515--build-merkle-tree-python--af09cf84-37e1-40ee-86b9-0fad10e446bf/004.py  SHA256: f6ffe0901bd66c09a25f31fc843f7b518b46c983ee6ff20d9eac6f6ac345a6ea
# Function to generate Merkle proof for a leaf node
def generate_merkle_proof(tree, index):
    proof = []
    current_index = index

    for level in tree:
        if current_index % 2 == 0:
            sibling_index = current_index + 1
        else:
            sibling_index = current_index - 1

        if sibling_index < len(level):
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
