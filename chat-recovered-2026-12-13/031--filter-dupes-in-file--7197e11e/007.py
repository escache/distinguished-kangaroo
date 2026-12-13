# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/009.py  SHA256: 1e2da488bd6ab951ef4eecfedcb263a5e22887d6d22b32d96cd8d9f43470efca
import base58
from hashlib import sha256, new as hashlib_new

file_path = '/home/dot/eth/wallet/converter/converter_output/34k_filter.txt'

try:
    with open(file_path, 'r') as file:
        for line in file:
            wif_key = line.strip()
            raw_key = base58.b58decode(wif_key)
            private_key = raw_key[1:-4]

            sha = sha256(private_key).digest()
            hash160 = hashlib_new('ripemd160')
            hash160.update(sha)
            hash160_digest = hash160.digest()

            mainnet_version_byte = b'\x00' + hash160_digest
            checksum = sha256(sha256(mainnet_version_byte).digest()).digest()[:4]
            compressed_address = base58.b58encode(mainnet_version_byte + checksum)

            print("WIF Key:", wif_key)
            print("Compressed Bitcoin Address:", compressed_address.decode())
    
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
except IOError:
    print(f"Error reading from file '{file_path}'.")
