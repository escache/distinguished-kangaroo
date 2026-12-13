# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Build Merkle Tree Python
# Conversation ID: af09cf84-37e1-40ee-86b9-0fad10e446bf
# Created: 2024-07-13T04:07:25.336091+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1515--build-merkle-tree-python--af09cf84-37e1-40ee-86b9-0fad10e446bf/003.py  SHA256: 0ed369f863afc4935acac96c731f92dbfd54f372eecb8804c4bdd67139adbdef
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
