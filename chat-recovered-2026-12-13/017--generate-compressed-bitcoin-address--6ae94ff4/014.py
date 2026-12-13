# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/014.py  SHA256: 73f7bdc584a3be37ac99053415703d9035ef317f92b8fe2ed9f18e4228239a3a
from pycoin.ecdsa import generator_secp256k1
from pycoin.encoding import public_pair_to_sec, hash160_sec_to_bitcoin_address
import random
import string

def private_key_to_compressed_address(private_key_hex):
    # Convert the private key from hexadecimal to an integer
    private_key_int = int(private_key_hex, 16)
    
    # Generate the public key
    public_key_point = generator_secp256k1 * private_key_int
    public_key_sec = public_pair_to_sec(public_key_point)
    
    # Compress the public key
    compressed_public_key = public_key_sec[:33]
    
    # Generate the compressed Bitcoin address from the compressed public key
    bitcoin_address = hash160_sec_to_bitcoin_address(compressed_public_key, address_prefix=b'\x6f')
    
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
