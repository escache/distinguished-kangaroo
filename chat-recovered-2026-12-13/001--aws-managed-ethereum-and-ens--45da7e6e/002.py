# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: AWS managed Ethereum and ENS
# Conversation ID: 45da7e6e-488c-47a0-b40f-20713fa6bc5b
# Created: 2023-03-21T04:51:49.137723+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0025--aws-managed-ethereum-and-ens--45da7e6e-488c-47a0-b40f-20713fa6bc5b/005.py  SHA256: 9aef4ad5f7dda061bedeec515c4f5d9c84c91e8fca574a05b90699255e0a3587
import hashlib
import base58

address = '13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so'
prefix = '000000000000000000000000000000000000000000000001a838b13505b26867'

for i in range(1000000):
    # Generate the private key by concatenating the prefix with the index i
    private_key = bytes.fromhex(prefix + f'{i:06x}')

    # Calculate the public key from the private key
    public_key = hashlib.sha256(private_key).digest()
    public_key = hashlib.new('ripemd160', public_key).digest()

    # Calculate the Bitcoin address from the public key
    extended_public_key = bytes.fromhex('00') + public_key
    checksum = hashlib.sha256(hashlib.sha256(extended_public_key).digest()).digest()[:4]
    address_bytes = extended_public_key + checksum
    generated_address = base58.b58encode(address_bytes).decode()

    # Check if the generated address matches the given address
    if generated_address == address:
        print(f'Private key found: {private_key.hex()}')
        break
