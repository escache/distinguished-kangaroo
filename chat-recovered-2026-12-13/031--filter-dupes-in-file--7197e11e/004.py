# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/005.py  SHA256: b845def4ea5509212ffc41b677cf2939469449ced89cc2ae5911b6b0aa4df37f
import base58
from hashlib import sha256

# Example WIF private key
wif_key = "5Kb8kLf9zgWQnogidDA76MzPL6TsZZY36hWXMssSzNydYXYB9KF"

# Extract the private key from the WIF format
raw_key = base58.b58decode(wif_key)

# Remove the first byte (0x80) and the last 4 bytes (checksum)
private_key = raw_key[1:-4]

# Calculate the Bitcoin address
sha = sha256(private_key).digest()
hash160 = hashlib.new('ripemd160')
hash160.update(sha)
hash160_digest = hash160.digest()

# Add the version byte (0x00 for mainnet) to the hash160 digest
mainnet_version_byte = b'\x00' + hash160_digest

# Calculate the checksum
checksum = sha256(sha256(mainnet_version_byte).digest()).digest()[:4]

# Append the checksum to the mainnet_version_byte
mainnet_address = base58.b58encode(mainnet_version_byte + checksum)

print("Bitcoin Address:", mainnet_address.decode())
