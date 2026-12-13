# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert Private Key Address
# Conversation ID: 0bafc533-5ae6-421a-bf6e-d9aac30af376
# Created: 2024-09-02T20:58:16.893745+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1600--convert-private-key-address--0bafc533-5ae6-421a-bf6e-d9aac30af376/001.py  SHA256: 1b18493a6c78abf81427355c8349d3725dd4fbd661fed3f093fa45ec4cbae78f
from hashlib import sha256, new
import base58
from ecdsa import SigningKey, SECP256k1

# Given private key in hexadecimal format
private_key_hex = "000000000000000000000000000000000000000000000000000000008BCB41DA1C5E7ADE0"

# 1. Convert private key to public key
private_key = bytes.fromhex(private_key_hex)
sk = SigningKey.from_string(private_key, curve=SECP256k1)
vk = sk.verifying_key

# Get the compressed public key (if y is even, prefix is 02, if odd, prefix is 03)
public_key_bytes = vk.to_string()
if public_key_bytes[-1] % 2 == 0:
    compressed_public_key = b'\x02' + public_key_bytes[:32]
else:
    compressed_public_key = b'\x03' + public_key_bytes[:32]

# 2. Generate the Bitcoin address
# Perform SHA-256 hash
sha256_bpk = sha256(compressed_public_key).digest()

# Perform RIPEMD-160 hash
ripemd160 = new('ripemd160')
ripemd160.update(sha256_bpk)
public_key_hash = ripemd160.digest()

# Prepend version byte (0x00 for mainnet)
versioned_key_hash = b'\x00' + public_key_hash

# Double SHA-256 hash for checksum
checksum = sha256(sha256(versioned_key_hash).digest()).digest()[:4]

# Append checksum to the versioned key hash
binary_address = versioned_key_hash + checksum

# Convert to Base58 encoding
bitcoin_address = base58.b58encode(binary_address).decode()

print("Bitcoin Address:", bitcoin_address)
