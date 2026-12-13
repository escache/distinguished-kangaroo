# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Pink Heart Art Description
# Conversation ID: 671c50c1-9610-8004-8adc-7d4fc4ee26a0
# Created: 2024-10-26T02:15:29.908333+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1673--pink-heart-art-description--671c50c1-9610-8004-8adc-7d4fc4ee26a0/001.py  SHA256: f5537d50f1104dce7d1b91f74b99909905045049823c55ba653e69332162a69c
import hashlib
import ecdsa
import base58

# 64-character hexadecimal string (your private key)
hex_private_key = "5869e4ae22a7a5af25275fa5b12b4021ea5ac1902ac98ff71535da9d19b7bb4a"

# Step 1: Convert hex private key to bytes
private_key_bytes = bytes.fromhex(hex_private_key)

# Step 2: Generate the public key
sk = ecdsa.SigningKey.from_string(private_key_bytes, curve=ecdsa.SECP256k1)
vk = sk.get_verifying_key()
public_key_bytes = b"\x04" + vk.to_string()  # Adding prefix 0x04 for uncompressed public key

# Step 3: Perform SHA-256 and RIPEMD-160 hashing to get the public key hash
sha256_pk = hashlib.sha256(public_key_bytes).digest()
ripemd160 = hashlib.new("ripemd160")
ripemd160.update(sha256_pk)
public_key_hash = ripemd160.digest()

# Step 4: Prepend version byte (0x00 for mainnet) and perform Base58Check encoding
versioned_pk = b"\x00" + public_key_hash
checksum = hashlib.sha256(hashlib.sha256(versioned_pk).digest()).digest()[:4]
address_bytes = versioned_pk + checksum
bitcoin_address = base58.b58encode(address_bytes).decode("utf-8")

# Display the results
print("Private Key (Hex):", hex_private_key)
print("Bitcoin Address:", bitcoin_address)
