# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle Solution
# Conversation ID: 0361c3a1-42f4-485b-9f3a-c908e2040589
# Created: 2024-05-25T05:39:34.440770+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1332--bitcoin-puzzle-solution--0361c3a1-42f4-485b-9f3a-c908e2040589/004.py  SHA256: 21dfee709f86a0bc55a21c56964b385da3bc5c9c1ad48cbc40ae5d80768d51b3
import os
import ecdsa
import hashlib

# Step 1: Generate Private Key
private_key = os.urandom(32)  # Generate 256-bit random number
print(f"Private Key: {private_key.hex()}")

# Step 2: Compute Public Key
sk = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
vk = sk.verifying_key
public_key = b'\x04' + vk.to_string()
print(f"Public Key: {public_key.hex()}")

# Step 3: Generate Bitcoin Address
sha256_pk = hashlib.sha256(public_key).digest()
ripemd160 = hashlib.new('ripemd160')
ripemd160.update(sha256_pk)
hashed_public_key = ripemd160.digest()
print(f"Hashed Public Key: {hashed_public_key.hex()}")

# Add version byte (0x00 for Main Network)
versioned_hashed_pk = b'\x00' + hashed_public_key

# Perform double SHA-256 hash
checksum = hashlib.sha256(hashlib.sha256(versioned_hashed_pk).digest()).digest()[:4]
address_bytes = versioned_hashed_pk + checksum

# Convert to Base58
alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
base58 = int.from_bytes(address_bytes, 'big')
base58_address = ''
while base58 > 0:
    base58, mod = divmod(base58, 58)
    base58_address = alphabet[mod] + base58_address

# Handle leading zeroes
n = 0
while versioned_hashed_pk[n] == 0:
    n += 1
base58_address = '1' * n + base58_address

print(f"Bitcoin Address: {base58_address}")
