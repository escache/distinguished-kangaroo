# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/008.py  SHA256: a712e366c3abacac9b7b82eec94a8b6e06f3de9e3ec516b67a4de9f48947b5ef
import base58
from hashlib import sha256, new as hashlib_new

# Path to the file containing the WIF private keys
file_path = 'wif_keys.txt'

try:
    with open(file_path, 'r') as file:
        for line in file:
            wif_key = line.strip()

            # Extract the private key from the WIF format
            raw_key = base58.b58decode(wif_key)

            # Remove the first byte (0x80) and the last 4 bytes (checksum)
            private_key = raw_key[1:-4]

            # Calculate the Bitcoin address for compressed public key
            sha = sha256(private_key).digest()
            hash160 = hashlib_new('ripemd160')
            hash160.update(sha)
            hash160_digest = hash160.digest()

            mainnet_version_byte = b'\x00' + hash160_digest
            checksum = sha256(sha256(mainnet_version_byte).digest()).digest()[:4]
            compressed_address = base58.b58encode(mainnet_version_byte + checksum)

            # Calculate the Bitcoin address for uncompressed public key
            uncompressed_private_key = b'\x04' + private_key
            sha = sha256(uncompressed_private_key).digest()
            hash160 = hashlib_new('ripemd160')
            hash160.update(sha)
            hash160_digest = hash160.digest()

            mainnet_version_byte = b'\x00' + hash160_digest
            checksum = sha256(sha256(mainnet_version_byte).digest()).digest()[:4]
            uncompressed_address = base58.b58encode(mainnet_version_byte + checksum)

            print("WIF Key:", wif_key)
            print("Compressed Bitcoin Address:", compressed_address.decode())
            print("Uncompressed Bitcoin Address:", uncompressed_address.decode())
            print()
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
except IOError:
    print(f"Error reading from file '{file_path}'.")
