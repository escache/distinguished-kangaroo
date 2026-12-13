# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/001.py  SHA256: 6cb91e57ef1696517506e073e0b3fca6125c75ccf673e2267cf13e0b0970cbc1
import bitcoin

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

# Replace 'your_private_key_here' with the actual private key in hexadecimal format
private_key_hex = 'your_private_key_here'
compressed_address = private_key_to_compressed_address(private_key_hex)
print("Compressed Bitcoin Address:", compressed_address)
