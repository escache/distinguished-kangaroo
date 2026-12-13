# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Bitcoin private key.
# Conversation ID: c1a3efef-159b-425e-b73a-4155c58ba4fd
# Created: 2023-09-06T17:23:36.818739+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0442--generate-bitcoin-private-key--c1a3efef-159b-425e-b73a-4155c58ba4fd/001.py  SHA256: 092319ec0cfd1aef42ee35449c68508c606fcd137f0a9a6fe4427e0173787c42
import os
import hashlib
import base58

# Generate a random 256-bit number (private key)
private_key = os.urandom(32)

# Add the version byte for mainnet (0x80)
extended_key = b'\x80' + private_key

# Calculate the checksum
checksum = hashlib.sha256(hashlib.sha256(extended_key).digest()).digest()[:4]

# Append the checksum to the extended key
extended_key += checksum

# Encode the extended private key in Base58
wif_private_key = base58.b58encode(extended_key).decode()

print("Bitcoin Private Key (WIF format):", wif_private_key)
