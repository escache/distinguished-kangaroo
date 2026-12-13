# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Unidentified Characters Summarized
# Conversation ID: dc59a9c3-eec6-471d-a134-0255e2d5d720
# Created: 2024-04-21T00:49:53.207307+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1226--unidentified-characters-summarized--dc59a9c3-eec6-471d-a134-0255e2d5d720/005.py  SHA256: eda57fd504dc34e0bc7dc04eba3d1594675626a6a94b02539b9941ce98783a67
import base58
import hashlib

# Assuming 'raw_key_hex' is the raw hexadecimal private key string
raw_key_hex = "your_raw_private_key_here"

# Convert the raw key from hexadecimal to bytes
raw_key_bytes = bytes.fromhex(raw_key_hex)

# Add the version byte (0x80 for mainnet, 0xEF for testnet) to the front of the raw key
extended_key_bytes = b"\x80" + raw_key_bytes

# Perform SHA-256 hash twice on the extended key
hash1 = hashlib.sha256(extended_key_bytes).digest()
hash2 = hashlib.sha256(hash1).digest()

# Take the first 4 bytes of the double hash as the checksum
checksum = hash2[:4]

# Append the checksum to the extended key
extended_key_with_checksum = extended_key_bytes + checksum

# Convert the extended key with checksum to base58
wif_key = base58.b58encode(extended_key_with_checksum)

print(wif_key.decode())
