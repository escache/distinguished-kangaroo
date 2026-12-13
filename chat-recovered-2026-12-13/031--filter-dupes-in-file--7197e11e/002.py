# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/003.py  SHA256: 03009ab52f5934256a3fd7c40d6cbd905a4db31a80f395932dabdf03b8f6ad8d
from ecdsa import SigningKey, SECP256k1
from hashlib import sha256
from ethereum.utils import privtoaddr

# Path to the file containing the WIF private key
file_path = 'wif_key.txt'

try:
    with open(file_path, 'r') as file:
        wif_key = file.read().strip()

        # Extract the private key from the WIF format
        # (skip this step if you already have the raw private key)
        raw_key = wif_key[1:].decode('base58')

        # Remove the last 4 bytes (checksum) and the first byte (0x80)
        private_key = raw_key[:-8]

        # Decode the private key to bytes
        private_key_bytes = bytes.fromhex(private_key)

        # Create the SigningKey object
        sk = SigningKey.from_string(private_key_bytes, curve=SECP256k1)

        # Calculate the Ethereum address
        address = privtoaddr(private_key)

        print("Address:", address.hex())
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
except IOError:
    print(f"Error reading from file '{file_path}'.")
