# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Address Conversion
# Conversation ID: 9706ecfd-4b16-4284-b6e2-6c20bed8b62a
# Created: 2024-04-06T23:39:48.948524+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1204--bitcoin-address-conversion--9706ecfd-4b16-4284-b6e2-6c20bed8b62a/003.py  SHA256: dfbe7bed5991b0dde0c43d02c8f74bf6a5df92b38687045949cb57c055b51de7
from ecdsa import SigningKey
import hashlib
import base58

# Decode the WIF private key
wif_private_key = "L3p3Avf44Eo9zP9v5QxJJLwL5y2rQJyN2VpH7K22D9WfXYt8HzP2"
decoded_private_key = base58.b58decode(wif_private_key)

# Extract the raw private key (excluding the WIF version byte and checksum)
raw_private_key = decoded_private_key[1:-4]

# Derive the corresponding public key
signing_key = SigningKey.from_string(raw_private_key, curve=ecdsa.SECP256k1)
verifying_key = signing_key.verifying_key
public_key = bytes.fromhex("04") + verifying_key.to_string()

# Generate the Bitcoin address from the public key
ripemd160 = hashlib.new('ripemd160')
ripemd160.update(hashlib.sha256(public_key).digest())
hashed_public_key = bytes.fromhex("00") + ripemd160.digest()
checksum = hashlib.sha256(hashlib.sha256(hashed_public_key).digest()).digest()[:4]
bitcoin_address = base58.b58encode(hashed_public_key + checksum)

print("Bitcoin Address:", bitcoin_address.decode())
