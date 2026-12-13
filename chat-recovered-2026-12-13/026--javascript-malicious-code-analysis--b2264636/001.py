# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: JavaScript Malicious Code Analysis
# Conversation ID: b2264636-05f4-414b-82b4-757a9cb272f8
# Created: 2024-01-02T19:02:49.703554+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0899--javascript-malicious-code-analysis--b2264636-05f4-414b-82b4-757a9cb272f8/001.py  SHA256: 305be44582853c643d66fef9856c0a5ca07bbf645286c6cebf02b308e63ca777
from eth_keys import keys
from eth_utils import decode_hex

def private_key_to_address(private_key_hex):
    # Decode the hexadecimal private key
    private_key_bytes = decode_hex(private_key_hex)
    
    # Create a private key object
    private_key = keys.PrivateKey(private_key_bytes)

    # Derive the public key
    public_key = private_key.public_key

    # Derive the Ethereum address from the public key
    eth_address = public_key.to_checksum_address()
    
    return eth_address

# Example usage
private_key_hex = "your-private-key-hex"
address = private_key_to_address(private_key_hex)
print("Ethereum Address:", address)
