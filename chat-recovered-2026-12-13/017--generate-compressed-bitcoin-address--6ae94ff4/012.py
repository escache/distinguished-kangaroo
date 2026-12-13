# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/012.py  SHA256: 6844f931c5461b4bbc667432fe19d5ad6f91de6092363369c76029d5f6252aa8
import bitcoin
import random
import string
from bitcoin.base58 import hash160_to_p2pkh

def private_key_to_compressed_address(private_key_hex):
    # Convert the private key from hexadecimal to bytes
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # Get the corresponding public key
    public_key = bitcoin.privkey_to_pubkey(private_key_bytes)
    
    # Compress the public key
    compressed_public_key = bitcoin.compress(public_key)
    
    # Generate the compressed Bitcoin address from the compressed public key
    witness_program = bitcoin.hash160(compressed_public_key)
    bitcoin_address = hash160_to_p2pkh(witness_program, 0x00)  # Mainnet version
    
    return bitcoin_address

def generate_random_key_suffix(length):
    return ''.join(random.choices(string.hexdigits[:-6], k=length))

target_address = "13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so"
found = False

while not found:
    random_suffix = generate_random_key_suffix(17)
    private_key_hex = '00000000000000000000000000000000000000000000000' + random_suffix
    compressed_address = private_key_to_compressed_address(private_key_hex)
    
    if compressed_address == target_address:
        found = True
        print("Match Found:")
        print("Private Key:", private_key_hex)
        print("Compressed Bitcoin Address:", compressed_address)
        break
