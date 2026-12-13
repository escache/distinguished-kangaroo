# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Build Merkle Tree Python
# Conversation ID: af09cf84-37e1-40ee-86b9-0fad10e446bf
# Created: 2024-07-13T04:07:25.336091+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1515--build-merkle-tree-python--af09cf84-37e1-40ee-86b9-0fad10e446bf/014.py  SHA256: b060ddaf260ebc3deae9068cb7ca194f9f5ee4d117bf71cb461fa6bca404b556
import hashlib
from typing import List

class MerkleTree:
    def __init__(self, data: List[str]):
        self.leaves = [self.hash_data(bytes.fromhex(leaf)) for leaf in data]
        self.tree = self.build_tree(self.leaves)

    @staticmethod
    def hash_data(data: bytes) -> bytes:
        return hashlib.sha256(data).digest()

    def build_tree(self, leaves: List[bytes]) -> List[List[bytes]]:
        tree = [leaves]
        while len(tree[-1]) > 1:
            layer = []
            for i in range(0, len(tree[-1]), 2):
                left = tree[-1][i]
                right = tree[-1][i + 1] if i + 1 < len(tree[-1]) else left
                layer.append(self.hash_data(left + right))
            tree.append(layer)
        return tree

    def get_root(self) -> bytes:
        return self.tree[-1][0] if self.tree else b''

    def get_proof(self, index: int) -> List[bytes]:
        proof = []
        for layer in self.tree[:-1]:
            sibling_index = index ^ 1
            if sibling_index < len(layer):
                proof.append(layer[sibling_index])
            index >>= 1
        return proof

    def verify_proof(self, leaf: bytes, proof: List[bytes], root: bytes) -> bool:
        computed_hash = leaf
        for sibling_hash in proof:
            if computed_hash < sibling_hash:
                computed_hash = self.hash_data(computed_hash + sibling_hash)
            else:
                computed_hash = self.hash_data(sibling_hash + computed_hash)
        return computed_hash == root

def main():
    # The given keys in hexadecimal format
    data = [
        "0000000000000000000000000000000000000000000000000000000000000001",
        "0000000000000000000000000000000000000000000000000000000000000003",
        "0000000000000000000000000000000000000000000000000000000000000007",
        "000000000000000000000000000000000000000000000000000000000000000b",
        "000000000000000000000000000000000000000000000000000000000000000f"
    ]
    
    merkle_tree = MerkleTree(data)

    root = merkle_tree.get_root()
    print(f"Merkle Root: {root.hex()}")

    for index, leaf in enumerate(data):
        proof = merkle_tree.get_proof(index)
        print(f"Proof for leaf at index {index}: {[p.hex() for p in proof]}")

        leaf_bytes = bytes.fromhex(leaf)
        is_valid = merkle_tree.verify_proof(leaf_bytes, proof, root)
        print(f"Verification result for leaf {leaf}: {is_valid}")

if __name__ == "__main__":
    main()
