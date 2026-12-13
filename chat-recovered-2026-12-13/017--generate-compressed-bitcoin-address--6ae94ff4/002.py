# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/002.py  SHA256: 79c9727dd91b1d94c34245006654c4861ff02487776b30ec9dca0bc91726152f
import bitcoin
import random
import string

def private_key_to_compressed_address(private_key_hex):
    # Convert the private key from hexadecimal to bytes
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # Get the corresponding public key
    public_key = bitcoin.privkey_to_pubkey(private_key_bytes)
    
    # Compress the public key
    compressed_public_key = bitcoin.compress(public_key)
    
    # Generate the Bitcoin address from the compressed public key
    bitcoin_address = bitcoin.pubkey_to_address(compressed_public_key, version=0x6f)
    
    return bitcoin_address

def generate_random_key_suffix(length):
    return ''.join(random.choices(string.hexdigits[:-6], k=length))

# Generate and test 10 random Bitcoin keys
for _ in range(10):
    random_suffix = generate_random_key_suffix(17)
    private_key_hex = '00000000000000000000000000000000000000000000000' + random_suffix
    compressed_address = private_key_to_compressed_address(private_key_hex)
    print("Private Key:", private_key_hex)
    print("Compressed Bitcoin Address:", compressed_address)
    print("")
